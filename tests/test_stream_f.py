#!/usr/bin/env python3
"""tests/test_stream_f.py — Editor (Stream F) offline acceptance.

§8 done-when: a post naming a non-nameable customer fails BEFORE drafting; a public caption contains
no word off the plain list; every planned row carries a suggestion id and a why now; evergreen stays
a minority. Plus the X link rule and the two-round revision limit.
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("crew", "tests/fakes", "tests/fixtures", "db"):
    sys.path.insert(0, str(ROOT / sub))

import editor
from editor import Candidate, feasibility, readability_check, link_placement_for, plan, review_revision
from fake_ledger import FakeLedger

PASS = FAIL = 0
ON = date(2026, 7, 15)
APPROVED_CLAIM = "NeoEHR keeps working offline and syncs when the connection returns."


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print(f"  ok    {name}")
    else:
        FAIL += 1; print(f"  FAIL  {name}  {detail}")


def _cand(**over):
    base = dict(suggestion_id="sugg-1", platform="linkedin", audience="trade", pillar="product",
                angle="offline-first", why_now="NHIA note 2026-07-12")
    base.update(over)
    return Candidate(**base)


# ── feasibility runs BEFORE drafting ─────────────────────────────────────────
def test_non_nameable_customer_fails_before_drafting():
    led = FakeLedger()
    c = _cand(names_customer="cust-noname-nodesc", names_product="prod-live")
    ok, reasons = feasibility(led, c, on_date=ON)
    check("feasibility: a non-nameable customer fails the check", ok is False and any("consent" in r for r in reasons))
    rows, backlog = plan(led, [c], on_date=ON)
    check("plan: that post never reaches a row (filed to backlog with a reason)",
          rows == [] and any(b.suggestion_id == "sugg-1" for b in backlog))


def test_feasibility_other_gates():
    led = FakeLedger()
    check("feasibility: an unmentionable product is filed",
          feasibility(led, _cand(names_product="prod-unmentionable"), on_date=ON)[0] is False)
    check("feasibility: an unapproved claim is filed",
          feasibility(led, _cand(needs_claim="Plural moved billions last quarter."), on_date=ON)[0] is False)
    check("feasibility: a topic run in the last 30 days is filed",
          feasibility(led, _cand(topic_key="offline"), on_date=ON, recent_topic_keys=["offline"])[0] is False)
    check("feasibility: a clean candidate passes",
          feasibility(led, _cand(names_customer="cust-twoproduct", names_product="prod-live",
                                 needs_claim=APPROVED_CLAIM), on_date=ON)[0] is True)


# ── readability: no word off the plain list ──────────────────────────────────
def test_public_plain_list():
    check("readability: a public caption with plain-list words is flagged",
          readability_check("Our seamless end to end ecosystem", "public") == ["ecosystem", "end to end", "seamless"])
    check("readability: our own jargon is flagged too",
          "sync" in readability_check("We sync the intake surface", "public"))
    check("readability: a clean public caption has no offenders",
          readability_check("Your test results reach the doctor before you do.", "public") == [])


# ── the plan carries suggestion id + why now, evergreen a minority ───────────
def test_plan_rows_trace_and_carry_why_now():
    led = FakeLedger()
    rows, _ = plan(led, [_cand(suggestion_id="s1"), _cand(suggestion_id="s2", platform="x")], on_date=ON)
    check("plan: every planned row carries a suggestion id", all(r.suggestion_id for r in rows))
    check("plan: every planned row carries a why-now", all(r.why_now for r in rows))


def test_evergreen_minority():
    led = FakeLedger()
    cands = [_cand(suggestion_id="d1")]                                   # 1 dated
    cands += [_cand(suggestion_id=f"e{i}", why_now="", evergreen=True) for i in range(3)]  # 3 evergreen
    rows, backlog = plan(led, cands, on_date=ON)
    ndat = sum(1 for r in rows if not r.evergreen)
    neve = sum(1 for r in rows if r.evergreen)
    check("plan: evergreen never exceeds dated (kept a minority)", neve <= ndat, f"{neve}>{ndat}")
    check("plan: the excess evergreen is filed, not force-fit",
          any(b.reason == "evergreen over the minority cap" for b in backlog))


def test_reviewer_load_cut():
    led = FakeLedger()
    cands = [_cand(suggestion_id=f"s{i}") for i in range(4)]
    rows, backlog = plan(led, cands, on_date=ON, capacity=2)
    check("plan: volume is cut to reviewer capacity", len(rows) == 2)
    check("plan: the cut posts are filed with a reason",
          sum(1 for b in backlog if b.reason == "cut for reviewer load this week") == 2)


# ── the X link rule + two-round revisions ────────────────────────────────────
def test_link_rule():
    check("link: X without approved spend -> first comment",
          link_placement_for("x", has_link=True, spend_approved=False) == "first_comment")
    check("link: X with approved spend -> body", link_placement_for("x", has_link=True, spend_approved=True) == "body")
    check("link: no link -> none", link_placement_for("linkedin", has_link=False, spend_approved=False) == "none")


def test_two_round_revisions():
    check("revise: a clean caption is ok", review_revision("A clear line.", "trade", round_number=1) == "ok")
    check("revise: a plain-list word needs changes (round 1)",
          review_revision("A seamless line.", "trade", round_number=1) == "needs_changes")
    check("revise: a third failed round kills the post",
          review_revision("A seamless line.", "trade", round_number=3) == "killed")


def main() -> int:
    print("Stream F (Editor) — offline acceptance\n")
    print("feasibility before drafting:"); test_non_nameable_customer_fails_before_drafting()
    print("feasibility gates:");           test_feasibility_other_gates()
    print("public plain list:");           test_public_plain_list()
    print("plan traces:");                 test_plan_rows_trace_and_carry_why_now()
    print("evergreen minority:");          test_evergreen_minority()
    print("reviewer load:");               test_reviewer_load_cut()
    print("link rule:");                   test_link_rule()
    print("revisions:");                   test_two_round_revisions()
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
