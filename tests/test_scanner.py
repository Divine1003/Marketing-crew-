#!/usr/bin/env python3
"""tests/test_scanner.py — Stream C offline acceptance (no network, no DB).

Covers the acceptance criteria: a scan logs scan_item rows; no-go hits are
recorded and never surfaced; surfaced rows carry relevance/risk/half-life;
business-hours gating works. Plus unit checks on the no-go screen, classifier,
and rubric scorer.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
for sub in ("scanner", "crew", "db"):
    sys.path.insert(0, str(ROOT / sub))

from classify import classify, opportunity_type   # noqa: E402
from models import RawItem                          # noqa: E402
from no_go import NoGoScreen                        # noqa: E402
from score import Scorer                            # noqa: E402
import scan as scan_mod                             # noqa: E402

PASS = FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print(f"  ok    {name}")
    else:
        FAIL += 1; print(f"  FAIL  {name}  {detail}")


# ── fake ledger captures writes, no DB ───────────────────────────────────────
class FakeLedger:
    def __init__(self):
        self.scans, self.items = [], []
        self._sid = 0

    def brand_id(self, slug="plural-health"):
        return "BID"

    def log_scan(self, brand_id, **kw):
        self._sid += 1
        sid = f"scan-{self._sid}"
        self.scans.append({"id": sid, **kw})
        return sid

    def create_item(self, brand_id, **kw):
        iid = f"item-{len(self.items)+1}"
        self.items.append({"id": iid, **kw})
        return iid


def load_items():
    raw = json.loads((ROOT / "scanner" / "fixtures" / "sample_scan.json").read_text())
    return [RawItem(**{k: v for k, v in r.items() if not k.startswith("_")}) for r in raw]


# ── no-go screen ─────────────────────────────────────────────────────────────
def test_no_go_screen():
    screen = NoGoScreen.load(competitors=["Helium Health", "Reliance HMO", "LifeBank"])
    check("no-go: medical-advice ask is killed",
          screen.check("What should I take for my fever and what dosage?") == "no_go.solicitable_medical_advice")
    check("no-go: politics is killed",
          screen.check("Vote for the APC candidate this election") == "no_go.politics_and_elections")
    check("no-go: competitor name + dispute cue is killed",
          screen.check("Helium Health is a total scam") == "no_go.competitor_disputes")
    check("no-go: competitor name WITHOUT dispute cue passes",
          screen.check("Helium Health launched a new feature today") is None)
    check("no-go: clean operational post passes",
          screen.check("Clinics going offline-first for patient records") is None)


# ── classifier ───────────────────────────────────────────────────────────────
def test_classifier():
    check("classify: question opportunity", opportunity_type("Anyone recommend an EHR?") == "question")
    check("classify: complaint opportunity", opportunity_type("Your app keeps crashing, terrible") == "complaint")
    check("classify: misinformation opportunity", opportunity_type("this miracle cure works") == "misinformation")
    ev = classify(RawItem(source="e", bucket="events", text="conf"))
    check("classify: events -> event/digest/no-platform",
          ev.content_kind == "event" and ev.lane == "digest" and ev.platform is None)
    rep = classify(RawItem(source="x", bucket="brand_competitor", text="anyone?", platform="x"))
    check("classify: brand_competitor -> reply/fast_lane on source platform",
          rep.content_kind == "reply" and rep.lane == "fast_lane" and rep.platform == "x")
    tr = classify(RawItem(source="x", bucket="trends", text="trend", platform=None), primary_platform="linkedin")
    check("classify: platform-agnostic trend -> primary platform", tr.platform == "linkedin")


# ── scorer ───────────────────────────────────────────────────────────────────
def test_scorer():
    sc = Scorer.load()
    reply = RawItem(source="x", bucket="brand_competitor", platform="x", author_followers=4200,
                    text="Anyone using an EHR for Nigerian clinics? keeps timing out, support poor")
    r = sc.score(reply, classify(reply))
    check("score: clean reply surfaces with relevance+risk+half_life",
          r.surface and r.relevance > 0 and r.risk is not None and r.half_life_hours > 0, r.reason)
    misinfo = RawItem(source="x", bucket="brand_competitor", text="this miracle supplement, anyone tried?")
    rm = sc.score(misinfo, classify(misinfo))
    check("score: misinformation never surfaces (flag-only)", rm.surface is False, rm.reason)


# ── full pipeline (the acceptance criteria) ──────────────────────────────────
def test_scan_pipeline():
    led = FakeLedger()
    settings = scan_mod.load_settings()
    summary = scan_mod.run_once(led, settings=settings, items=load_items())

    check("scan: every item logged to scan_item (8)", len(led.scans) == 8, str(len(led.scans)))
    check("scan: summary counts", summary == {
        "scanned": 8, "no_go": 2, "surfaced": 3, "logged_only": 3,
        "by_kind": {"reply": 1, "trend_post": 1, "event": 1}}, str(summary))

    no_go_scans = [s for s in led.scans if s.get("no_go_hit")]
    check("scan: no-go hits recorded (2)", len(no_go_scans) == 2, str(len(no_go_scans)))
    check("scan: no-go hits never surfaced",
          all(s["surfaced"] is False for s in no_go_scans))
    # no content_item exists whose origin scan was a no-go row
    no_go_ids = {s["id"] for s in no_go_scans}
    check("scan: no content_item created from a no-go row",
          all(it.get("origin_scan_id") not in no_go_ids for it in led.items))

    check("scan: exactly 3 surfaced content_items", len(led.items) == 3, str(len(led.items)))
    check("scan: surfaced items carry relevance/risk/half_life",
          all(it["relevance"] is not None and it["risk"] is not None and it["half_life_hours"] is not None
              for it in led.items))
    reply = next((it for it in led.items if it["kind"] == "reply"), None)
    check("scan: reply carries platform + target_post_url",
          reply and reply["platform"] == "x" and reply["target_post_url"] is not None)
    event = next((it for it in led.items if it["kind"] == "event"), None)
    check("scan: event has no platform (CHECK-safe)", event and event["platform"] is None)


# ── business-hours gate ──────────────────────────────────────────────────────
def test_business_hours_gate():
    settings = scan_mod.load_settings()
    wat = ZoneInfo("Africa/Lagos")
    biz = datetime(2026, 6, 30, 10, 0, tzinfo=wat)        # Tue 10:00 WAT
    sat = datetime(2026, 7, 4, 10, 0, tzinfo=wat)         # Sat 10:00 WAT
    evening = datetime(2026, 6, 30, 22, 0, tzinfo=wat)    # Tue 22:00 WAT
    early = datetime(2026, 6, 30, 6, 0, tzinfo=wat)       # Tue 06:00 WAT (before 07:00)
    check("hours: Tue 10:00 WAT is business hours", scan_mod.is_business_hours(biz, settings))
    check("hours: Saturday IS business hours (weekends included, decisions §3)",
          scan_mod.is_business_hours(sat, settings))
    check("hours: Tue 22:00 is not (end exclusive)", not scan_mod.is_business_hours(evening, settings))
    check("hours: Tue 06:00 is not (before 07:00)", not scan_mod.is_business_hours(early, settings))


def main() -> int:
    print("Stream C — scanner offline acceptance\n")
    print("no-go screen:");   test_no_go_screen()
    print("classifier:");     test_classifier()
    print("scorer:");         test_scorer()
    print("scan pipeline:");  test_scan_pipeline()
    print("business hours:"); test_business_hours_gate()
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
