#!/usr/bin/env python3
"""tests/test_lanes.py — Stream F offline acceptance (no network, no DB).

Acceptance: a reply candidate produces a card with the original-post link + draft
within the half-life window; approving records posted_at + content_event; the cap
blocks the (N+1)th reply; event items land in the digest with deadlines. Plus the
no-go post-screen, variation guard, staleness skip, trend card, and SLA timer.
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("crew", "db", "scanner", "surfaces/fastlane_bot"):
    sys.path.insert(0, str(ROOT / sub))

import lanes                                  # noqa: E402  crew/lanes.py
import variation                              # noqa: E402  crew/variation.py
from lanes import LaneConfig, route           # noqa: E402
from no_go import NoGoScreen                  # noqa: E402  scanner/no_go.py
from card import make_card, render_text, sla_remaining_minutes   # noqa: E402
from bot import InMemoryBot, apply_card_action                   # noqa: E402

PASS = FAIL = 0
NOW = datetime(2026, 6, 30, 12, 0, tzinfo=timezone.utc)


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print(f"  ok    {name}")
    else:
        FAIL += 1; print(f"  FAIL  {name}  {detail}")


# ── fake ledger mirroring the transition contracts ───────────────────────────
class FakeLedger:
    def __init__(self, replies_today=0):
        self._rt = replies_today
        self.items: dict[str, dict] = {}
        self.events: list[tuple[str, str]] = []
        self.event_details: dict[str, dict] = {}

    def _ev(self, i, t): self.events.append((i, t))
    def _it(self, i): return self.items.setdefault(i, {})

    def reply_cap_ok(self, brand_id, cap): return self._rt < cap

    def set_draft(self, i, *, body, link_url=None, link_place="none", title=None, actor="agent", actor_id=None):
        self._it(i)["body"] = body; self._ev(i, "drafted")

    def submit_for_review(self, i, actor="agent"):
        self._it(i)["status"] = "awaiting_review"; self._ev(i, "awaiting_review")

    def review(self, i, verdict, reviewed_by, edited=False, kill_reason=None):
        self._it(i)["status"] = {"approve": "approved", "edit": "approved", "kill": "killed"}[verdict]
        self._it(i)["kill_reason"] = kill_reason
        self._ev(i, {"approve": "approved", "edit": "edited", "kill": "killed"}[verdict])

    def mark_posted(self, i, external_post_id=None, actor="human", actor_id=None):
        self._it(i)["status"] = "posted"; self._it(i)["posted_at"] = "now"; self._ev(i, "posted")

    def expire(self, i, actor="system"):
        self._it(i)["status"] = "expired"; self._ev(i, "expired")

    def add_event_detail(self, i, **kw): self.event_details[i] = kw


def events_for(led, i): return [e[1] for e in led.events if e[0] == i]


def reply_item(**over):
    base = dict(id="r1", kind="reply", platform="x", lane="fast_lane",
                target_post_url="https://x.com/ada/status/1", relevance=0.8, risk=0.3,
                half_life_hours=3, surfaced_at=(NOW - timedelta(minutes=20)).isoformat(),
                source_text="Anyone got an EHR that works for a small Lagos clinic?")
    base.update(over)
    return base


CLEAN_REPLY = "Happy to help — NeoEHR is built for small Nigerian clinics and cuts record errors fast."
screen = NoGoScreen.load(competitors=["Helium Health", "Reliance HMO", "LifeBank"])


# ── reply lane: card with link + draft, within half-life ─────────────────────
def test_reply_carded():
    led = FakeLedger(replies_today=0)
    res = route(reply_item(), ledger=led, brand_id="BID", now=NOW,
                drafter=lambda kind, it: CLEAN_REPLY, screen=screen,
                recent_replies=[], card_factory=make_card,
                config=LaneConfig(daily_reply_cap=5, sla_minutes=120))
    check("reply: outcome carded", res.outcome == "carded", res.reason)
    check("reply: card carries original-post link",
          res.card and res.card.original_post_link == "https://x.com/ada/status/1")
    check("reply: card carries the draft", res.card and res.card.draft == CLEAN_REPLY)
    check("reply: drafted + submitted to review", events_for(led, "r1") == ["drafted", "awaiting_review"])


# ── approve records posted_at + content_event ────────────────────────────────
def test_approve_records_posted():
    led = FakeLedger()
    route(reply_item(), ledger=led, brand_id="BID", now=NOW, drafter=lambda k, i: CLEAN_REPLY,
          screen=screen, card_factory=make_card, config=LaneConfig(sla_minutes=120))
    status = apply_card_action(led, "r1", "approve", reviewed_by="ada")
    check("approve: status posted", status == "posted" and led.items["r1"]["status"] == "posted")
    check("approve: posted_at set", led.items["r1"].get("posted_at") is not None)
    check("approve: records approved + posted events", "approved" in events_for(led, "r1") and "posted" in events_for(led, "r1"))


# ── cap blocks the (N+1)th reply ─────────────────────────────────────────────
def test_cap_blocks():
    led = FakeLedger(replies_today=5)          # ratified daily cap = 5
    res = route(reply_item(id="r6"), ledger=led, brand_id="BID", now=NOW,
                drafter=lambda k, i: CLEAN_REPLY, screen=screen, card_factory=make_card,
                config=LaneConfig(daily_reply_cap=5))
    check("cap: (N+1)th reply blocked", res.outcome == "blocked_cap", res.reason)
    check("cap: no draft, no card on block", res.card is None and "r6" not in led.items)


# ── event → digest with deadlines ────────────────────────────────────────────
def test_event_digest():
    led = FakeLedger()
    item = dict(id="e1", kind="event", platform=None, lane="digest",
                event={"cfp_deadline": "2026-07-20", "location": "Lagos",
                       "action_type": "speak", "est_cost_ngn": 0})
    res = route(item, ledger=led, brand_id="BID", now=NOW, drafter=lambda k, i: "", card_factory=make_card)
    check("event: routed to digest", res.outcome == "digested" and res.lane == "digest")
    check("event: deadlines persisted to event_detail",
          led.event_details["e1"]["cfp_deadline"] == "2026-07-20" and led.event_details["e1"]["location"] == "Lagos")
    check("event: no fast-lane card", res.card is None)


# ── post-screen + variation + staleness ──────────────────────────────────────
def test_screen_blocks_draft():
    led = FakeLedger()
    res = route(reply_item(), ledger=led, brand_id="BID", now=NOW,
                drafter=lambda k, i: "The recommended dosage to take is two tablets daily.",
                screen=screen, card_factory=make_card)
    check("screen: drafted reply tripping no-go is killed", res.outcome == "blocked_screen", res.reason)
    check("screen: killed with a reason", led.items["r1"]["kill_reason"].startswith("no-go:"))


def test_variation_blocks():
    led = FakeLedger()
    recent = ["NeoEHR is built for small Nigerian clinics and cuts record errors fast"]
    res = route(reply_item(), ledger=led, brand_id="BID", now=NOW,
                drafter=lambda k, i: CLEAN_REPLY, screen=screen, recent_replies=recent,
                card_factory=make_card, config=LaneConfig(variation_threshold=0.6))
    check("variation: near-duplicate reply blocked", res.outcome == "blocked_variation", res.reason)
    check("variation: killed with low_variation reason", led.items["r1"]["kill_reason"] == "low_variation")


def test_stale_skip():
    led = FakeLedger()
    stale = reply_item(surfaced_at=(NOW - timedelta(hours=5)).isoformat(), half_life_hours=3)
    res = route(stale, ledger=led, brand_id="BID", now=NOW, drafter=lambda k, i: CLEAN_REPLY,
                screen=screen, card_factory=make_card)
    check("stale: past half-life skipped + expired", res.outcome == "skipped_stale" and led.items["r1"]["status"] == "expired")


def test_trend_card():
    led = FakeLedger()
    item = dict(id="t1", kind="trend_post", platform="linkedin", lane="fast_lane",
                relevance=0.9, risk=0.15, half_life_hours=4,
                surfaced_at=(NOW - timedelta(minutes=10)).isoformat())
    res = route(item, ledger=led, brand_id="BID", now=NOW,
                drafter=lambda k, i: "Clinics going offline-first cut downtime errors. Here's how.",
                card_factory=make_card, config=LaneConfig(sla_minutes=120))
    check("trend: carded", res.outcome == "carded")
    check("trend: card kind trend_post, no reply link",
          res.card.kind == "trend_post" and res.card.original_post_link is None)


# ── SLA timer + variation unit ───────────────────────────────────────────────
def test_sla_timer():
    item = reply_item()
    item["awaiting_review_at"] = NOW.isoformat()
    card = make_card(item, draft=CLEAN_REPLY, now=NOW, sla_minutes=120)
    check("sla: remaining ~ full window at start", sla_remaining_minutes(card, NOW) == 120)
    over = NOW + timedelta(minutes=200)
    check("sla: overdue rendered", "OVERDUE" in render_text(card, over))
    check("sla: card text shows the original-post link", "replying to:" in render_text(card, NOW))


def test_variation_unit():
    check("jaccard: identical ~1.0", variation.jaccard("a b c", "a b c") == 1.0)
    check("jaccard: disjoint 0.0", variation.jaccard("a b", "c d") == 0.0)
    check("too_similar: catches near-duplicate",
          variation.too_similar("the cat sat", ["the cat sat down"], 0.6))


def main() -> int:
    print("Stream F — reactive lanes offline acceptance\n")
    print("reply lane:"); test_reply_carded(); test_approve_records_posted(); test_cap_blocks()
    print("event lane:"); test_event_digest()
    print("guards:"); test_screen_blocks_draft(); test_variation_blocks(); test_stale_skip()
    print("trend lane:"); test_trend_card()
    print("card/sla:"); test_sla_timer(); test_variation_unit()
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
