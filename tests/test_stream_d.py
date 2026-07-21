#!/usr/bin/env python3
"""tests/test_stream_d.py — Scout (Stream D) offline acceptance.

§8 done-when: a blocked item never surfaces and records its rule; a trending drug topic surfaces as
a flag with a risk note; a brand name flags and an active ingredient does not; a point of view with
no bandwagon answer never surfaces; research leads never ping a person.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("crew", "scanner", "tests/fakes", "tests/fixtures", "db"):
    sys.path.insert(0, str(ROOT / sub))

import scout
from scout import ScoutItem, scout_gate
from no_go import NoGoScreen
from fake_ledger import FakeLedger

PASS = FAIL = 0
NOW = datetime(2026, 7, 15, 12, 0)
COMPETITORS = ["Helium Health", "Reliance Health"]
SCREEN = NoGoScreen.load(competitors=COMPETITORS)


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print(f"  ok    {name}")
    else:
        FAIL += 1; print(f"  FAIL  {name}  {detail}")


def gate(text):
    return scout_gate(text, screen=SCREEN, competitors=COMPETITORS, customers=["Bingham Clinic"])


# ── the three-state gate ─────────────────────────────────────────────────────
def test_gate_blocks():
    g = gate("What should I take for my fever and what dosage?")
    check("gate: advice about one person's care BLOCKS", g.state == "block" and g.reason == "block.care_advice")
    g = gate("Our Series B fundraise closes next month at unpublished pricing.")
    check("gate: confidential (fundraise/pricing) BLOCKS", g.state == "block" and g.reason == "block.confidential")
    g = gate("Yesterday patient Adaeze was admitted with complications.")
    check("gate: identifiable patient data BLOCKS", g.state == "block" and g.reason == "block.patient_data")


def test_gate_brand_vs_ingredient():
    g = gate("Ozempic prices are climbing in Lagos pharmacies.")
    check("gate: a medicine named by BRAND flags (regulatory)",
          g.state == "flag" and "brand" in g.reason and g.regulatory is True, g.reason)
    g = gate("Semaglutide distribution logistics improved across Nigeria this quarter.")
    check("gate: the ACTIVE INGREDIENT alone does not flag as brand",
          g.state != "block" and "brand" not in g.reason, g.reason)


def test_gate_flags():
    g = gate("Helium Health announced a new hospital product today.")
    check("gate: a named competitor flags", g.state == "flag" and "competitor" in g.reason, g.reason)


# ── the pipeline: surface / block / park / bandwagon ─────────────────────────
def test_block_never_surfaces_records_rule():
    led = FakeLedger()
    r = scout.run_item(ScoutItem(text="What dosage should I take for my fever?", bucket="mentions"),
                       screen=SCREEN, now=NOW, competitors=COMPETITORS, ledger=led)
    check("pipeline: a blocked item never surfaces", r.surfaced is False and r.gate_state == "block")
    check("pipeline: the block is recorded with its rule in scan_item",
          led.scan_item[-1]["gate_state"] == "block" and led.scan_item[-1]["no_go_hit"] == "block.care_advice"
          and led.scan_item[-1]["drop_reason"] == "hard_block")
    check("pipeline: no content_item was surfaced for a block", led.content_item == {})


def test_research_lead_never_pings():
    led = FakeLedger()
    r = scout.run_item(ScoutItem(text="Interesting long-term shift in clinic software adoption.", bucket="research"),
                       screen=SCREEN, now=NOW, ledger=led)
    check("pipeline: a research lead is parked (sorted research_lead, not surfaced)",
          r.sort == "research_lead" and r.surfaced is False and r.drop_reason == "research_lead")
    check("pipeline: a research lead surfaces no content_item", led.content_item == {})


def test_bandwagon():
    led = FakeLedger()
    no_answer = ScoutItem(text="Everyone is posting about clinic downtime today.", bucket="trends",
                          pillar="point_of_view", bandwagon_answer="")
    r = scout.run_item(no_answer, screen=SCREEN, now=NOW, ledger=led)
    check("pipeline: a point of view with no bandwagon answer never surfaces",
          r.surfaced is False and r.drop_reason == "below_bar")

    led2 = FakeLedger()
    with_answer = ScoutItem(text="Everyone is posting about clinic downtime today.", bucket="trends",
                            pillar="point_of_view", kind_hint="trending_hashtag",
                            bandwagon_answer="We have the offline-sync data from real Nigerian clinics.")
    r2 = scout.run_item(with_answer, screen=SCREEN, now=NOW, ledger=led2)
    check("pipeline: a point of view WITH a bandwagon answer surfaces",
          r2.surfaced is True and r2.content_item_id is not None)
    check("pipeline: worth-acting-until is set from the table (hashtag = +24h)",
          r2.worth_until == datetime(2026, 7, 16, 12, 0))


def test_flag_marks_regulatory_second_approver():
    led = FakeLedger()
    r = scout.run_item(ScoutItem(text="Ozempic supply in Nigeria, our systems view.", bucket="trends",
                                 pillar="category_education"),
                       screen=SCREEN, now=NOW, ledger=led)
    check("pipeline: a regulatory flag surfaces requiring a second approver",
          r.surfaced is True and r.regulatory is True
          and led.content_item[r.content_item_id]["second_approver_required"] is True)


def main() -> int:
    print("Stream D (Scout) — offline acceptance\n")
    print("gate blocks:");        test_gate_blocks()
    print("brand vs ingredient:");test_gate_brand_vs_ingredient()
    print("gate flags:");         test_gate_flags()
    print("block pipeline:");     test_block_never_surfaces_records_rule()
    print("research leads:");     test_research_lead_never_pings()
    print("bandwagon:");          test_bandwagon()
    print("regulatory flag:");    test_flag_marks_regulatory_second_approver()
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
