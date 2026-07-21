#!/usr/bin/env python3
"""tests/test_stream_l.py — Analyst (Stream L) offline acceptance.

§8 done-when: pass two cannot run before pass one is saved (enforced); no proposal without a cited
row; a guardrail breach stops every growth proposal; no proposal reduces the share of opinions on
grounds of cost. Plus: at most three, falsifiable, reason-code -> agent, and locked levers refused.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("crew", "dashboard", "tests/fakes", "tests/fixtures", "db"):
    sys.path.insert(0, str(ROOT / sub))

import analyst
import analytics
from analyst import Report, Proposal, measure, save_report, propose, validate_proposal
from fake_ledger import FakeLedger

PASS = FAIL = 0
PERIOD = "2026-07-16"


def ck(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print(f"  ok    {name}")
    else:
        FAIL += 1; print(f"  FAIL  {name}  {detail}")


def _prop(**over):
    base = dict(lever="format", direction="increase", metric="engagement_rate", audience="trade",
                falsifier="engagement_rate does not rise over three weeks", cited_row="rollup-1")
    base.update(over)
    return Proposal(**base)


def _report(**over):
    base = dict(period=PERIOD, scoreboard=[], guardrails={"breached": False}, kill_by_reason={},
                kill_points_to={}, people={}, research={})
    base.update(over)
    return Report(**base)


# ── done-when 1: pass two cannot run before pass one is saved ─────────────────
def test_save_before_propose():
    led = FakeLedger()
    r = _report()
    raised = False
    try:
        propose(led, r, [_prop()])
    except RuntimeError:
        raised = True
    ck("two-pass: propose refuses to run on an unsaved report", raised)
    save_report(led, r)
    ck("two-pass: after saving pass one, propose runs", propose(led, r, [_prop()]) == [_prop()] or len(propose(led, r, [_prop()])) == 1)


# ── done-when 2: no proposal without a cited row ─────────────────────────────
def test_cited_row_required():
    led = FakeLedger(); r = save_report(led, _report())
    ck("cite: a proposal with no cited row is rejected", validate_proposal(_prop(cited_row="")) is not None)
    out = propose(led, r, [_prop(cited_row=""), _prop(cited_row="rollup-9")])
    ck("cite: the no-row proposal is dropped, the cited one survives",
       len(out) == 1 and out[0].cited_row == "rollup-9")


# ── done-when 3: a guardrail breach stops all growth proposals ───────────────
def test_guardrail_stops_growth():
    led = FakeLedger()
    r = save_report(led, _report(guardrails={"breached": True}))
    correction = _prop(kind="correction", direction="reduce", metric="negative_sentiment", affects="")
    out = propose(led, r, [_prop(), _prop(), correction])
    ck("guardrail: a breach drops every growth proposal", all(p.kind == "correction" for p in out))
    ck("guardrail: only a correction survives", len(out) == 1 and out[0].kind == "correction")


# ── done-when 4: never reduce opinions on grounds of cost ────────────────────
def test_no_optimising_voice_away():
    led = FakeLedger(); r = save_report(led, _report())
    voice_cut = _prop(lever="pillar_mix", direction="reduce", affects="point_of_view",
                      rationale="point-of-view posts are too expensive to approve")
    ck("voice: reducing opinions on cost grounds is rejected", validate_proposal(voice_cut) is not None)
    ck("voice: it never reaches the output", propose(led, r, [voice_cut]) == [])


# ── the rest of the rules ────────────────────────────────────────────────────
def test_at_most_three():
    led = FakeLedger(); r = save_report(led, _report())
    out = propose(led, r, [_prop(lever="format"), _prop(lever="hook"), _prop(lever="timing"),
                           _prop(lever="topic")])
    ck("three: at most three proposals are returned", len(out) == 3)


def test_locked_levers_refused():
    ck("locked: the reply cap cannot be proposed", validate_proposal(_prop(lever="reply_cap")) is not None)
    ck("locked: the targets cannot be proposed", validate_proposal(_prop(lever="targets")) is not None)
    ck("locked: the gate cannot be proposed", validate_proposal(_prop(lever="gate")) is not None)
    ck("falsifiable: a proposal with no falsifier is rejected", validate_proposal(_prop(falsifier="")) is not None)


def test_measure_reason_codes_and_no_blend():
    led = FakeLedger()
    t = led.create_content_item(kind="scheduled_post", audience="trade", copy="a")
    p = led.create_content_item(kind="scheduled_post", audience="public", copy="b")
    analytics.ingest_snapshot(led, content_item_id=t, captured_at="2026-07-16T09:00", metric="reach", value=3000)
    analytics.ingest_snapshot(led, content_item_id=p, captured_at="2026-07-16T09:00", metric="reach", value=800000)
    analytics.recompute_rollups(led, period=PERIOD)
    led.add_review_feedback(t, scope="words", verdict="reject", reason="does not sound like us")
    led.add_review_feedback(p, scope="post", verdict="reject", reason="wrong timing")
    rep = measure(led, period=PERIOD, guardrails={"negative_sentiment": 0.2})
    ck("measure: a kill reason is mapped to the agent it implicates",
       rep.kill_points_to.get("does not sound like us") == "Editor"
       and rep.kill_points_to.get("wrong timing") == "Editor's scheduling")
    ck("measure: guardrail breach is flagged", rep.guardrails["breached"] is True)
    auds = {row["audience"] for row in rep.scoreboard}
    ck("measure: the scoreboard is split by audience, never blended", auds == {"trade", "public"})


def main() -> int:
    print("Stream L (Analyst) — offline acceptance\n")
    print("save before propose:"); test_save_before_propose()
    print("cited row:");          test_cited_row_required()
    print("guardrail:");          test_guardrail_stops_growth()
    print("voice not optimised away:"); test_no_optimising_voice_away()
    print("at most three:");      test_at_most_three()
    print("locked levers:");      test_locked_levers_refused()
    print("measure:");            test_measure_reason_codes_and_no_blend()
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
