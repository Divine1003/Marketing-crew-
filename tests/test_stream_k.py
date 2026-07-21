#!/usr/bin/env python3
"""tests/test_stream_k.py — analytics + console part two (Stream K) offline acceptance.

§8 done-when: ingestion is repeatable; no number blends audiences; a post we cannot find says so
rather than reporting zero; the four HITL counters (nobody opened / opened-undecided /
approved-never-posted / approved-never-applied) appear separately.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("dashboard", "tests/fakes", "tests/fixtures", "db"):
    sys.path.insert(0, str(ROOT / sub))

import analytics
from fake_ledger import FakeLedger

PASS = FAIL = 0
PERIOD = "2026-07-16"
AT = "2026-07-16T09:00"


def ck(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print(f"  ok    {name}")
    else:
        FAIL += 1; print(f"  FAIL  {name}  {detail}")


# ── done-when 1: ingestion is repeatable ─────────────────────────────────────
def test_repeatable_ingestion():
    led = FakeLedger()
    cid = led.create_content_item(kind="scheduled_post", audience="trade", copy="offline first")
    for _ in range(2):                              # nightly re-run
        analytics.ingest_snapshot(led, content_item_id=cid, captured_at=AT, metric="reach", value=1200)
        analytics.recompute_rollups(led, period=PERIOD)
    ck("repeatable: re-ingesting the same snapshot does not duplicate", len(led.performance_snapshot) == 1)
    ck("repeatable: re-running rollups yields one stable row", len(led.metric_rollup) == 1
       and led.metric_rollup[0]["value"] == 1200)


# ── done-when 2: no number blends audiences ──────────────────────────────────
def test_no_blend_audiences():
    led = FakeLedger()
    t = led.create_content_item(kind="scheduled_post", audience="trade", copy="trade post")
    p = led.create_content_item(kind="scheduled_post", audience="public", copy="public post")
    analytics.ingest_snapshot(led, content_item_id=t, captured_at=AT, metric="reach", value=2_000)
    analytics.ingest_snapshot(led, content_item_id=p, captured_at=AT, metric="reach", value=900_000)
    analytics.recompute_rollups(led, period=PERIOD)
    by = analytics.rollups_by_audience(led, period=PERIOD)
    ck("no-blend: trade and public are separate numbers, never averaged",
       by["trade"]["reach"] == 2_000 and by["public"]["reach"] == 900_000)
    ck("no-blend: there is no single blended reach row",
       len([r for r in led.metric_rollup if r["metric"] == "reach"]) == 2)


# ── done-when 3: a post we cannot find says so, never a zero ──────────────────
def test_post_resolution():
    led = FakeLedger()
    # a reply carries its pasted link
    r = led.create_content_item(kind="reply", posted_url="https://x.com/ada/status/9", external_post_id="x9")
    ck("resolve: a reply uses its pasted link",
       analytics.resolve_post(led, r, now=datetime(2026, 7, 16, 12, 0))["status"] == "resolved")

    # a scheduled own-page post found by caption match
    s = led.create_content_item(kind="scheduled_post", copy="Records that follow the patient across sites",
                                scheduled_for=datetime(2026, 7, 16, 8, 0))
    page = [{"caption": "unrelated", "post_id": "z0"},
            {"caption": "Records that follow the patient across sites", "post_id": "li_555"}]
    res = analytics.resolve_post(led, s, now=datetime(2026, 7, 16, 12, 0), public_page=page)
    ck("resolve: a scheduled post is found by caption match", res["status"] == "resolved" and res["external_post_id"] == "li_555")

    # a scheduled post we cannot find -> says so, never a zero
    m = led.create_content_item(kind="scheduled_post", copy="A post that never shows up",
                                scheduled_for=datetime(2026, 7, 16, 8, 0))
    out = None
    for _ in range(3):
        out = analytics.resolve_post(led, m, now=datetime(2026, 7, 16, 12, 0), public_page=[], max_attempts=3)
    ck("resolve: after N attempts a missing post says so and asks a person",
       out["status"] == "not_found_ask_person" and led.content_item[m]["link_pending"] is True)
    ck("resolve: it reports no zero (no fabricated snapshot)",
       not any(sn["content_item_id"] == m for sn in led.performance_snapshot))


# ── done-when 4: four separate HITL counters ─────────────────────────────────
def test_four_hitl_counters():
    led = FakeLedger()
    led.create_content_item(kind="reply", state="expired", opened_at=None)                       # nobody opened
    led.create_content_item(kind="reply", state="expired", opened_at="2026-07-16T10:00")         # opened, undecided
    led.create_content_item(kind="scheduled_post", state="approved", posted_url=None, scheduled_for=None)  # approved, never posted
    led.add_proposal(week_start="2026-07-13", status="approved")                                 # approved, never applied
    c = analytics.hitl_counters(led)
    ck("counters: nobody opened it", c["nobody_opened"] == 1)
    ck("counters: opened and undecided", c["opened_undecided"] == 1)
    ck("counters: approved and never posted", c["approved_never_posted"] == 1)
    ck("counters: approved and never applied", c["approved_never_applied"] == 1)
    ck("counters: they are four separate numbers, not one average",
       sorted(c) == ["approved_never_applied", "approved_never_posted", "nobody_opened", "opened_undecided"])


def test_scoreboard_distance_from_target():
    led = FakeLedger()
    led.target.append({"id": "t1", "audience": "trade", "metric": "reach", "value": 800})
    cid = led.create_content_item(kind="scheduled_post", audience="trade", copy="x")
    analytics.ingest_snapshot(led, content_item_id=cid, captured_at=AT, metric="reach", value=1000)
    analytics.recompute_rollups(led, period=PERIOD)
    row = next(r for r in analytics.scoreboard(led, period=PERIOD) if r["metric"] == "reach")
    ck("scoreboard: distance from target is computed per audience",
       row["audience"] == "trade" and row["distance_from_target"] == 200)


def main() -> int:
    print("Stream K (analytics) — offline acceptance\n")
    print("repeatable ingestion:"); test_repeatable_ingestion()
    print("no blend:");             test_no_blend_audiences()
    print("post resolution:");      test_post_resolution()
    print("four counters:");        test_four_hitl_counters()
    print("scoreboard:");           test_scoreboard_distance_from_target()
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
