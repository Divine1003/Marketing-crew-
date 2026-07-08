#!/usr/bin/env python3
"""tests/test_dashboard.py — Stream G offline acceptance (no network, no DB).

Acceptance: scoreboard shows actual-vs-target per metric; activity stream
reflects content_event; latency/kill/edit derive from the audit log; ingestion
idempotent (re-run = same rollups). Pure metrics + a fake ledger; the console
HTML is smoke-rendered.
"""
from __future__ import annotations

import csv
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("dashboard", "crew", "db"):
    sys.path.insert(0, str(ROOT / sub))

import metrics as M            # noqa: E402
import ingest as ing          # noqa: E402
import console_data as cd      # noqa: E402
import render as rnd          # noqa: E402

PASS = FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print(f"  ok    {name}")
    else:
        FAIL += 1; print(f"  FAIL  {name}  {detail}")


# ── metrics ──────────────────────────────────────────────────────────────────
def test_metrics():
    snap = {"likes": 300, "comments": 40, "shares": 20, "saves": 10, "impressions": 30000}
    check("engagement = likes+comments+shares+saves", M.engagement(snap) == 370)
    check("engagement_rate = eng/impressions", M.engagement_rate([snap]) == round(370 / 30000, 4))

    snaps = [
        {"content_item_id": "i1", "fetched_at": "001", "reach": 5},
        {"content_item_id": "i1", "fetched_at": "002", "reach": 12},   # newer wins
        {"content_item_id": "i2", "fetched_at": "001", "reach": 8},
    ]
    latest = {s["content_item_id"]: s for s in M.latest_per_item(snaps)}
    check("latest_per_item keeps newest per item", latest["i1"]["reach"] == 12 and len(latest) == 2)


def test_rollup_idempotent_and_latest_wins():
    base = [
        {"content_item_id": "i1", "platform": "linkedin", "fetched_at": "001",
         "reach": 12000, "impressions": 30000, "likes": 300, "comments": 40, "shares": 20, "saves": 10, "link_clicks": 90},
        {"content_item_id": "i2", "platform": "linkedin", "fetched_at": "001",
         "reach": 8000, "impressions": 20000, "likes": 150, "comments": 10, "shares": 5, "saves": 5, "link_clicks": 40},
    ]
    r1 = M.rollup_post_metrics(base, "2026-06-22", "2026-06-28")
    r2 = M.rollup_post_metrics(base + base, "2026-06-22", "2026-06-28")   # re-ingested same period
    check("rollup idempotent: re-run = identical rows", r1 == r2, "differs")
    reach = next(r for r in r1 if r.metric == "reach")
    check("rollup: reach summed across items", reach.actual_value == 20000.0, str(reach.actual_value))
    er = next(r for r in r1 if r.metric == "engagement_rate")
    check("rollup: engagement_rate = total_eng/total_impr", er.actual_value == round(540 / 50000, 4), str(er.actual_value))

    newer = base + [{"content_item_id": "i1", "platform": "linkedin", "fetched_at": "002",
                     "reach": 99000, "impressions": 30000, "likes": 300, "comments": 40, "shares": 20, "saves": 10, "link_clicks": 90}]
    r3 = M.rollup_post_metrics(newer, "2026-06-22", "2026-06-28")
    reach3 = next(r for r in r3 if r.metric == "reach")
    check("rollup: newer snapshot wins (latest-per-item)", reach3.actual_value == 107000.0, str(reach3.actual_value))


def test_scoreboard_and_guardrails():
    rollups = [
        M.RollupRow("linkedin", "reach", 20000, "s", "e"),
        M.RollupRow("linkedin", "engagement_rate", 0.045, "s", "e"),
        M.RollupRow(None, "unfollow_rate", 0.030, "s", "e"),
    ]
    targets = [
        {"platform": "linkedin", "metric": "reach", "target_value": 40000},
        {"platform": "linkedin", "metric": "engagement_rate", "target_value": 0.040},
        {"platform": "group", "metric": "unfollow_rate", "target_value": 0.020, "is_guardrail": True},
    ]
    sb = {(s.metric, s.platform): s for s in M.scoreboard(rollups, targets)}
    check("scoreboard: behind when actual < 0.8*target", sb[("reach", "linkedin")].status == "behind")
    check("scoreboard: ahead when actual >= target", sb[("engagement_rate", "linkedin")].status == "ahead")
    check("scoreboard: guardrail breach when actual > ceiling", sb[("unfollow_rate", None)].status == "breach")
    check("scoreboard: carries actual + target per metric",
          sb[("reach", "linkedin")].actual == 20000 and sb[("reach", "linkedin")].target == 40000)


def test_hitl_from_audit():
    items = [
        {"verdict": "approve", "was_edited": False, "approval_seconds": 120},
        {"verdict": "edit", "was_edited": True, "approval_seconds": 300},
        {"verdict": "kill", "was_edited": False, "approval_seconds": None},
        {"verdict": "approve", "was_edited": False, "approval_seconds": 60},
        {"verdict": None},   # not yet reviewed -> excluded
    ]
    h = M.hitl_health(items)
    check("hitl: reviewed counts only verdicts", h["reviewed"] == 4)
    check("hitl: kill_rate from audit", h["kill_rate"] == 0.25)
    check("hitl: edit_rate from audit", h["edit_rate"] == 0.25)
    check("hitl: avg approval over present seconds", h["avg_approval_seconds"] == 160)


def test_activity_stream():
    events = [{"event_type": "drafted", "at": "2026-06-30T08:00"},
              {"event_type": "approved", "at": "2026-06-30T10:00"},
              {"event_type": "scheduled", "at": "2026-06-30T09:00"}]
    out = M.activity_stream(events, limit=2)
    check("activity: newest first + limit", [e["event_type"] for e in out] == ["approved", "scheduled"])


# ── ingestion (idempotent end-to-end with a fake ledger) ─────────────────────
class FakeLedger:
    def __init__(self, ext_map):
        self.ext = ext_map
        self.snaps = []
        self.rollups = {}
        self._seq = 0

    def item_id_by_external(self, brand_id, ext):
        return self.ext.get(ext)

    def add_snapshot(self, item_id, metrics):
        self._seq += 1
        self.snaps.append({"content_item_id": item_id, "platform": metrics.get("platform"),
                           "fetched_at": f"{self._seq:06d}",
                           **{k: metrics.get(k) for k in ("reach", "impressions", "likes",
                              "comments", "shares", "saves", "link_clicks")}})
        return "s"

    def snapshots_in_period(self, brand_id, s, e):
        return self.snaps

    def upsert_rollup(self, brand_id, platform, metric, ps, pe, val):
        self.rollups[(platform, metric, ps, pe)] = val   # upsert = overwrite


def write_csv(path):
    rows = [
        {"external_post_id": "x1", "platform": "linkedin", "reach": 12000, "impressions": 30000,
         "likes": 300, "comments": 40, "shares": 20, "saves": 10, "link_clicks": 90, "date": "2026-06-28"},
        {"external_post_id": "x2", "platform": "linkedin", "reach": 8000, "impressions": 20000,
         "likes": 150, "comments": 10, "shares": 5, "saves": 5, "link_clicks": 40, "date": "2026-06-28"},
        {"external_post_id": "ghost", "platform": "x", "reach": 1, "impressions": 1, "date": "2026-06-28"},
    ]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow(r)


def test_ingest_idempotent():
    with tempfile.TemporaryDirectory() as d:
        csv_path = Path(d) / "export.csv"
        write_csv(csv_path)
        led = FakeLedger({"x1": "i1", "x2": "i2"})   # 'ghost' unmatched
        src = ing.CSVExportSource(csv_path)

        s1 = ing.ingest_post_snapshots(led, "BID", src)
        check("ingest: matched rows ingested, unmatched skipped",
              s1 == {"ingested": 2, "unmatched": 1}, str(s1))
        ing.recompute_rollups(led, "BID", "2026-06-22", "2026-06-28")
        first = dict(led.rollups)

        ing.ingest_post_snapshots(led, "BID", ing.CSVExportSource(csv_path))   # re-run same export
        ing.recompute_rollups(led, "BID", "2026-06-22", "2026-06-28")
        check("ingest: re-run yields identical rollups (idempotent)", led.rollups == first, "rollups drifted")
        check("ingest: reach rollup correct",
              led.rollups[("linkedin", "reach", "2026-06-22", "2026-06-28")] == 20000.0)

        acct = [{"platform": "group", "metric": "follower_growth", "actual_value": 180},
                {"platform": "group", "metric": "unfollow_rate", "actual_value": 0.015}]
        n = ing.ingest_account_rollups(led, "BID", acct, "2026-06-22", "2026-06-28")
        check("ingest: account rollups upserted (group→null platform)",
              n == 2 and led.rollups[(None, "follower_growth", "2026-06-22", "2026-06-28")] == 180.0)


# ── console assembler + render ───────────────────────────────────────────────
def test_console_assemble_and_render():
    now = datetime(2026, 6, 30, 12, 0, tzinfo=timezone.utc)
    items = [
        {"status": "awaiting_review", "kind": "trend_post", "platform": "linkedin",
         "lane": "fast_lane", "id": "a", "awaiting_review_at": "2026-06-30T11:00+00:00"},   # 60 min
        {"status": "awaiting_review", "kind": "reply", "platform": "x",
         "lane": "fast_lane", "id": "b", "awaiting_review_at": "2026-06-29T12:00+00:00"},   # 1440 min (over)
        {"status": "approved", "verdict": "approve", "was_edited": False, "approval_seconds": 90},
    ]
    rollups = [M.RollupRow("linkedin", "reach", 20000, "s", "e")]
    targets = [{"platform": "linkedin", "metric": "reach", "target_value": 40000}]
    snaps = [{"content_item_id": "i1", "platform": "linkedin", "fetched_at": "1",
              "reach": 20000, "impressions": 50000, "likes": 400, "comments": 50, "shares": 30, "saves": 10}]
    events = [{"event_type": "approved", "actor": "human", "platform": "linkedin", "at": "2026-06-30T10:00"}]

    vm = cd.assemble(rollups=rollups, targets=targets, items=items, events=events,
                     snapshots=snaps, now=now, sla_minutes=120)
    check("console: scoreboard present (actual vs target)",
          vm["scoreboard"][0]["actual"] == 20000 and vm["scoreboard"][0]["target"] == 40000)
    check("console: attention sorted most-overdue first",
          vm["attention"][0]["id"] == "b" and vm["attention"][0]["over_sla"] is True)
    check("console: hitl from audit", vm["hitl"]["reviewed"] == 1 and vm["hitl"]["avg_approval_seconds"] == 90)
    check("console: impact ranks by engagement", vm["impact"][0]["engagement"] == 490)

    with tempfile.TemporaryDirectory() as d:
        path = rnd.build_console(vm, out_dir=d)
        doc = Path(path).read_text()
        check("render: console.html has scoreboard + sections",
              'class="score' in doc and "ops console" in doc and "HITL health" in doc)
        check("render: data sidecar emitted", (Path(d) / "console-data.json").exists())


def main() -> int:
    print("Stream G — dashboard offline acceptance\n")
    print("metrics:");   test_metrics(); test_rollup_idempotent_and_latest_wins()
    print("scoreboard:"); test_scoreboard_and_guardrails()
    print("hitl/activity:"); test_hitl_from_audit(); test_activity_stream()
    print("ingestion:"); test_ingest_idempotent()
    print("console:");   test_console_assemble_and_render()
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
