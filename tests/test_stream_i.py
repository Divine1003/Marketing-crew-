#!/usr/bin/env python3
"""tests/test_stream_i.py — the screens people use (Stream I) offline acceptance.

§8 done-when: rejecting slide three regenerates slide three only; every reject writes a scoped reason;
a second-approver item cannot ship on one approval; an unanswered second approval expires and is
counted; approving marks nothing posted; an unfinished pack ships on time with items marked not-ready;
an empty weekend rota says so; editing a card in Telegram and in the web app produces the same row.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("surfaces", "crew", "tests/fakes", "tests/fixtures", "db"):
    sys.path.insert(0, str(ROOT / sub))

import review_screen as rs
import approvals
import fastlane
import friday
from fake_ledger import FakeLedger

PASS = FAIL = 0
NOW = datetime(2026, 7, 17, 12, 0)
FIRST = {"role": "first", "handle": "@ada"}
SECOND = {"role": "second", "handle": "@risk"}


def ck(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print(f"  ok    {name}")
    else:
        FAIL += 1; print(f"  FAIL  {name}  {detail}")


def raises(fn, exc=Exception):
    try:
        fn(); return False
    except exc:
        return True


# ── slide three regenerates slide three only + scoped reasons ────────────────
def test_slide_reject_regenerates_only_that_slide():
    led = FakeLedger()
    cid = led.create_content_item(kind="scheduled_post")
    slides = ["s1", "s2", "s3", "s4"]
    out = rs.slide_action(led, cid, 2, "reject", reason="the third slide claims too much",
                          slides=slides, new_slide="s3-new")
    ck("slide: rejecting slide three regenerates slide three only",
       out[2] == "s3-new" and out == ["s1", "s2", "s3-new", "s4"] and slides[2] == "s3")
    ck("slide: the reject wrote a scoped (image, slide 3) reason",
       led.review_feedback[-1]["scope"] == "image" and led.review_feedback[-1]["slide_index"] == 2)
    ck("slide: regenerating/rejecting without a reason is refused",
       raises(lambda: rs.slide_action(led, cid, 1, "regenerate"), ValueError))


def test_every_reject_is_scoped():
    led = FakeLedger()
    cid = led.create_content_item(kind="scheduled_post")
    rs.reject_post(led, cid, FIRST, reason="says nothing")
    ck("reject: a post reject writes a scoped (post) reason", led.review_feedback[-1]["scope"] == "post")
    rs.words_action(led, cid, "reject", reason="does not sound like us")
    ck("reject: a words reject writes a scoped (words) reason", led.review_feedback[-1]["scope"] == "words")
    ck("reject: a post reject with no reason is refused",
       raises(lambda: rs.reject_post(led, cid, FIRST, reason=""), ValueError))
    ck("reject: a words edit with no reason is refused",
       raises(lambda: rs.words_action(led, cid, "edit", reason=None), ValueError))


# ── composing summary ────────────────────────────────────────────────────────
def test_composing_summary():
    line = rs.composing_summary({1: "accept", 2: "accept", 3: "regenerate", 4: "reject"})
    ck("summary: composes itself", line == "Accept 1 and 2 · Regenerate 3 · Reject 4", line)


# ── second approver: cannot ship on one approval; expires + counted ──────────
def test_second_approver():
    led = FakeLedger()
    cid = led.create_content_item(kind="reply", second_approver_required=True)
    state1 = rs.approve_post(led, cid, FIRST)
    ck("second: one approval does not ship a second-approver item",
       state1 == "awaiting_second" and approvals.is_shippable(led, cid) is False)
    state2 = rs.approve_post(led, cid, SECOND)
    ck("second: a throughput + a risk approval ships it",
       state2 == "approved" and approvals.is_shippable(led, cid) is True)

    led2 = FakeLedger()
    cid2 = led2.create_content_item(kind="reply", second_approver_required=True)
    rs.approve_post(led2, cid2, FIRST)                    # only one approval
    n = approvals.expire_unanswered_second(led2, cid2, now=datetime(2026, 7, 17, 15, 0),
                                           deadline=datetime(2026, 7, 17, 14, 0))
    ck("second: an unanswered second approval expires and is counted",
       led2.content_item[cid2]["state"] == "expired" and n == 1
       and led2.counters["second_approval_expired"] == 1)


def test_approving_posts_nothing():
    led = FakeLedger()
    cid = led.create_content_item(kind="scheduled_post")
    rs.approve_post(led, cid, FIRST)
    it = led.content_item[cid]
    ck("approve: approving marks nothing posted",
       it["state"] == "approved" and it["posted_url"] is None and it["posted_at"] is None)


# ── Friday freeze + notification ─────────────────────────────────────────────
def test_pack_freeze_and_rota():
    led = FakeLedger()
    ready = led.create_content_item(kind="scheduled_post"); led.set_item_state(ready, "approved")
    unfinished = led.create_content_item(kind="scheduled_post")   # still 'drafted'
    pack = friday.freeze_pack(led, [ready, unfinished], now=NOW)
    ck("pack: an unfinished pack still ships on time", pack["shipped"] is True)
    ck("pack: the unfinished item is marked not-ready",
       led.content_item[unfinished].get("not_ready") is True
       and any(r["not_ready"] for r in pack["rows"]))

    empty = friday.friday_notification(pack, rota=[])
    ck("rota: an empty weekend rota says so in the Friday message",
       empty["rota_empty"] is True and "nobody is on rota" in empty["rota_message"])
    named = friday.friday_notification(pack, rota=["@ada"])
    ck("rota: a named rota is reported", named["rota_empty"] is False and "@ada" in named["rota_message"])


# ── one queue, one state (Telegram and web) ──────────────────────────────────
def test_one_queue_one_state():
    led = FakeLedger()
    cid = led.create_content_item(kind="reply", draft="v0")
    fastlane.act(led, cid, "edit", by="@ada", surface="telegram", new_text="edited on phone")
    fastlane.act(led, cid, "edit", by="@ada", surface="web", new_text="edited on desktop")
    it = led.content_item[cid]
    ck("one-queue: editing in Telegram and web mutates the same single row",
       it["draft"] == "edited on desktop" and it["last_action"]["surface"] == "web"
       and len([k for k in led.content_item]) == 1)


def test_fastlane_card():
    led = FakeLedger()
    cid = led.create_content_item(kind="reply", target_post_url="https://x.com/ada/status/1",
                                  surfaced_at=datetime(2026, 7, 17, 11, 45))
    c = fastlane.card(led, cid, now=NOW, on_duty="@ada")
    ck("card: carries SLA countdown, the original-post link and the on-duty name",
       c["sla_remaining"] == 15 and c["original_post_link"].startswith("https://x.com") and c["on_duty"] == "@ada")
    due, escalate = fastlane.nudges_due(30)
    ck("card: nudges fire at 10/20/30 then escalate to the second approver", due == [10, 20, 30] and escalate)


def main() -> int:
    print("Stream I (the screens) — offline acceptance\n")
    print("slide three:");        test_slide_reject_regenerates_only_that_slide()
    print("scoped rejects:");     test_every_reject_is_scoped()
    print("composing summary:");  test_composing_summary()
    print("second approver:");    test_second_approver()
    print("approve != posted:");  test_approving_posts_nothing()
    print("pack freeze + rota:"); test_pack_freeze_and_rota()
    print("one queue one state:");test_one_queue_one_state()
    print("fast-lane card:");     test_fastlane_card()
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
