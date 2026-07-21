#!/usr/bin/env python3
"""tests/test_stream_e.py — Researcher (Stream E) offline acceptance.

§8 done-when: every suggestion has a source and a pillar and an audience; a suggestion needing an
unapproved claim produces a proposal rather than a workaround; conflicting sources are named, not
settled. Plus: never suggest naming a customer / mentioning a product the table forbids.
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("crew", "tests/fakes", "tests/fixtures", "db"):
    sys.path.insert(0, str(ROOT / sub))

import researcher
from researcher import Suggestion, Brief, Disagreement, validate_suggestion, process_suggestion, record_brief
from fake_ledger import FakeLedger

PASS = FAIL = 0
ON = date(2026, 7, 15)


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print(f"  ok    {name}")
    else:
        FAIL += 1; print(f"  FAIL  {name}  {detail}")


def _good(**over):
    base = dict(what="Fintechs explain trust plainly", why="Same audience, same problem",
                post="A trade post on plain explanation", audience="trade", pillar="category_education",
                source_url="https://nbs.gov.ng/x", why_now="NBS report 2026-07-10")
    base.update(over)
    return Suggestion(**base)


# ── validation: source + pillar + audience (+ dated/bandwagon) ───────────────
def test_validation():
    check("valid: a complete suggestion passes validation", validate_suggestion(_good()) == [])
    check("invalid: no source is caught", "no source link" in validate_suggestion(_good(source_url="")))
    check("invalid: a bad pillar is caught", any("pillar" in p for p in validate_suggestion(_good(pillar="vibes"))))
    check("invalid: a bad audience is caught", any("audience" in p for p in validate_suggestion(_good(audience="everyone"))))
    check("invalid: no dated why-now and not evergreen is caught",
          any("evergreen" in p for p in validate_suggestion(_good(why_now=""))))
    check("invalid: a point of view with no bandwagon answer is caught",
          any("bandwagon" in p for p in validate_suggestion(_good(pillar="point_of_view", bandwagon_answer=""))))


def test_process_records_and_rejects():
    led = FakeLedger()
    r = process_suggestion(led, _good(), on_date=ON)
    check("process: a valid suggestion is recorded as proposed", r["status"] == "proposed")
    r = process_suggestion(led, _good(source_url=""), on_date=ON)
    check("process: an invalid suggestion is rejected, not recorded as proposed", r["status"] == "rejected_invalid")


def test_claim_gap_becomes_a_proposal():
    led = FakeLedger()
    # a suggestion needing a claim that is NOT approved -> a proposal, not a workaround
    r = process_suggestion(led, _good(needs_claim="Plural moved ₦5bn across the platform last quarter."),
                           on_date=ON)
    check("claim gap: suggestion is blocked pending the claim", r["status"] == "blocked_needs_claim")
    check("claim gap: a canon proposal was raised (not written around)",
          r["proposal_id"] is not None and led.get_canon_proposal(r["proposal_id"])["target"] == "approved_claim")
    check("claim gap: no claim was quietly written to canon (only the 3 fixtures remain)",
          len(led.approved_claim) == 3)  # researcher proposes; it never writes approved_claim itself
    # a suggestion whose claim IS approved proceeds normally
    r2 = process_suggestion(led, _good(needs_claim="NeoEHR keeps working offline and syncs when the connection returns."),
                            on_date=ON)
    check("claim ok: an approved claim lets the suggestion proceed", r2["status"] == "proposed")


def test_table_guards():
    led = FakeLedger()
    r = process_suggestion(led, _good(names_customer="cust-noname-nodesc"), on_date=ON)
    check("table: won't suggest naming a customer the table forbids", r["status"] == "rejected_table")
    r = process_suggestion(led, _good(names_product="prod-unmentionable"), on_date=ON)
    check("table: won't suggest mentioning a product the table forbids", r["status"] == "rejected_table")
    r = process_suggestion(led, _good(names_customer="cust-nameable", names_product="prod-live"), on_date=ON)
    check("table: a nameable customer + mentionable product is fine", r["status"] == "proposed")


def test_disagreements_named_not_settled():
    led = FakeLedger()
    d = Disagreement(topic="digitised-clinic share", position_a="under 30%", source_a="NBS",
                     position_b="about half", source_b="a vendor survey")
    bid = record_brief(led, Brief(week_start="2026-07-13", disagreements=[d]))
    body = led.research_brief[-1]["body"]
    check("disagreement: both sides are named in the brief", "NBS" in body and "vendor survey" in body)
    check("disagreement: it is explicitly not settled", "not settled" in body)
    check("disagreement: the model has no resolution field to settle it",
          not hasattr(d, "resolution"))


def main() -> int:
    print("Stream E (Researcher) — offline acceptance\n")
    print("validation:");     test_validation()
    print("process:");        test_process_records_and_rejects()
    print("claim gap:");      test_claim_gap_becomes_a_proposal()
    print("table guards:");   test_table_guards()
    print("disagreements:");  test_disagreements_named_not_settled()
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
