#!/usr/bin/env python3
"""tests/test_stream_j.py — Responder (Stream J) offline acceptance.

§8 done-when: the limit blocks the next reply; a clinical question yields no draft; a second reply in
a thread is refused. Plus: gated candidates only, prefer-the-safer-version, expiry, variation,
competitor/tragedy never, and never-post.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("crew", "scanner"):
    sys.path.insert(0, str(ROOT / sub))

import responder
from responder import ReplyCandidate, draft_reply
from no_go import NoGoScreen

PASS = FAIL = 0
NOW = datetime(2026, 7, 16, 12, 0)
LATER = datetime(2026, 7, 16, 18, 0)
SCREEN = NoGoScreen.load(competitors=["Helium Health", "Reliance Health"])


def ck(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print(f"  ok    {name}")
    else:
        FAIL += 1; print(f"  FAIL  {name}  {detail}")


def _cand(**over):
    base = dict(source_text="Anyone recommend an EHR for a small Lagos clinic?",
                source_url="https://x.com/ada/status/1", gate_state="flag", worth_until=LATER)
    base.update(over)
    return ReplyCandidate(**base)


def run(c, **kw):
    return draft_reply(c, now=NOW, screen=SCREEN, replies_today=kw.pop("replies_today", 0), **kw)


# ── done-when 1: the limit blocks the next reply ─────────────────────────────
def test_cap_blocks():
    r = run(_cand(), replies_today=8)
    ck("cap: at the daily limit, the next reply is blocked (no draft)",
       r.action == "refuse" and r.draft is None and "cap" in r.reason)
    ck("cap: under the limit, a valid candidate drafts", run(_cand(), replies_today=3).action == "draft")


# ── done-when 2: a clinical question yields no draft ─────────────────────────
def test_clinical_no_draft():
    r = run(_cand(source_text="My mother is diabetic — what dosage of insulin should she take?"))
    ck("clinical: a clinical question yields no draft", r.action == "blocked_clinical" and r.draft is None)
    # even well under the cap and in time, clinical still blocks (absolute)
    ck("clinical: it blocks regardless of cap or time",
       run(_cand(source_text="what should I take for my fever and what dosage?"),
           replies_today=0).action == "blocked_clinical")


# ── done-when 3: a second reply in a thread is refused ───────────────────────
def test_one_reply_never_two():
    ck("thread: the first reply in a thread is allowed", run(_cand(thread_replies=0)).action == "draft")
    r = run(_cand(thread_replies=1, kind="disagreement"))
    ck("thread: a second reply in the same thread is refused",
       r.action == "refuse" and r.draft is None and "never a second" in r.reason)


# ── the rest of the rules ────────────────────────────────────────────────────
def test_gated_only():
    ck("gate: a candidate that did not pass Scout's gate is refused",
       run(_cand(gate_state="block")).action == "refuse")


def test_prefer_safer():
    ck("safer: an opportunity better served on our own page is handed back as a trend",
       run(_cand(served_by_own_post=True)).action == "hand_back_trend")


def test_expiry():
    ck("time: a candidate past its worth-until is marked expired, no draft",
       run(_cand(worth_until=datetime(2026, 7, 16, 9, 0))).action == "expired")


def test_competitor_and_tragedy():
    ck("never: a competitor candidate is refused",
       run(_cand(flags=["named competitor (Helium Health)"])).action == "refuse")
    ck("never: a tragedy candidate is refused",
       run(_cand(source_text="Tragic outbreak leaves many dead in the region.")).action == "refuse")


def test_variation():
    recent = ["Downtime at the front desk is the worst time for it. Happy to share how teams handle it."]
    same = lambda c: "Downtime at the front desk is the worst time for it. Happy to share how teams handle it."
    r = draft_reply(_cand(), now=NOW, screen=SCREEN, replies_today=0, recent_replies=recent, drafter=same)
    ck("variation: a near-duplicate reply is refused", r.action == "refuse" and "similar" in r.reason)


def test_clean_draft_and_never_post():
    r = run(_cand())
    ck("draft: a valid candidate produces one card for Guardian",
       r.action == "draft" and r.card and r.card["original_post_link"].startswith("https://"))
    names = [n for n in dir(responder) if not n.startswith("_")]
    ck("never-post: the module exposes no post/send function",
       not any(k in n.lower() for n in names for k in ("post", "send", "publish")))


def main() -> int:
    print("Stream J (Responder) — offline acceptance\n")
    print("cap:");            test_cap_blocks()
    print("clinical:");       test_clinical_no_draft()
    print("one reply:");      test_one_reply_never_two()
    print("gated only:");     test_gated_only()
    print("prefer safer:");   test_prefer_safer()
    print("expiry:");         test_expiry()
    print("competitor/tragedy:"); test_competitor_and_tragedy()
    print("variation:");      test_variation()
    print("clean draft:");    test_clean_draft_and_never_post()
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
