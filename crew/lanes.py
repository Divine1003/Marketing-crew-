"""crew/lanes.py — route surfaced candidates into their reactive lanes.

Three lanes (locked):
  • trend_post → own-post fast lane (draft, submit, card; post today)
  • reply      → reply lane (cap-gate → screen → draft → screen → variation →
                 card with the original-post deep link; human posts manually)
  • event      → digest lane (persist deadlines to event_detail; Friday digest)

Policy only. Drafting (drafter), the no-go screen (screen), and card building
(card_factory) are injected so this module stays free of the pipeline/scanner/
surface layers and is testable offline. The reply lane re-screens BEFORE and
AFTER drafting per the locked no-go-first rule.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from variation import too_similar


@dataclass
class LaneConfig:
    daily_reply_cap: int = 8          # canon/decisions.md §3 (ratified)
    variation_threshold: float = 0.6
    sla_minutes: int = 30             # reply SLA hard limit — canon/decisions.md §3
    sla_target_minutes: int = 15      # aim to reply within 15; escalate past 30


@dataclass
class RouteResult:
    item_id: str
    lane: str
    outcome: str            # carded | digested | blocked_cap | blocked_screen | blocked_variation | skipped_stale
    reason: str = ""
    card: object | None = None
    draft: str | None = None


def _parse(ts) -> datetime | None:
    if not ts:
        return None
    if isinstance(ts, datetime):
        return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def is_stale(item: dict, now: datetime) -> bool:
    """Past the half-life window measured from when it surfaced."""
    start = _parse(item.get("surfaced_at") or item.get("created_at"))
    hl = item.get("half_life_hours")
    if not start or not hl:
        return False
    return now > start + timedelta(hours=float(hl))


def route(item: dict, *, ledger, brand_id: str, now: datetime | None = None,
          drafter, screen=None, recent_replies=(), card_factory=None,
          config: LaneConfig | None = None) -> RouteResult:
    now = now or datetime.now(timezone.utc)
    cfg = config or LaneConfig()
    kind = item["kind"]
    item_id = item["id"]

    # ── event → digest (deadlines persisted; not a fast-lane card) ──
    if kind == "event":
        ev = item.get("event") or {}
        ledger.add_event_detail(
            item_id, event_date=ev.get("event_date"), cfp_deadline=ev.get("cfp_deadline"),
            reg_deadline=ev.get("reg_deadline"), location=ev.get("location"),
            action_type=ev.get("action_type"), est_cost_ngn=ev.get("est_cost_ngn"))
        return RouteResult(item_id, "digest", "digested",
                           reason="event added to digest with deadlines")

    # ── fast-lane kinds must be actioned within the half-life window ──
    if is_stale(item, now):
        ledger.expire(item_id)
        return RouteResult(item_id, "fast_lane", "skipped_stale",
                           reason="past half-life window")

    if kind == "reply":
        # cap FIRST — the (N+1)th reply of the day never gets drafted or carded
        if not ledger.reply_cap_ok(brand_id, cfg.daily_reply_cap):
            return RouteResult(item_id, "fast_lane", "blocked_cap",
                               reason=f"daily reply cap {cfg.daily_reply_cap} reached")

        # no-go screen on the ORIGINAL post before drafting
        src = item.get("source_text")
        if screen and src and (hit := screen.check(src)):
            ledger.review(item_id, verdict="kill", reviewed_by="screen", kill_reason=f"no-go:{hit}")
            return RouteResult(item_id, "fast_lane", "blocked_screen", reason=f"source no-go:{hit}")

        draft = drafter("reply", item)

        # no-go + claims-accuracy screen on the DRAFT too
        if screen:
            if hit := screen.check(draft):
                ledger.review(item_id, verdict="kill", reviewed_by="screen", kill_reason=f"no-go:{hit}")
                return RouteResult(item_id, "fast_lane", "blocked_screen", reason=f"draft no-go:{hit}")
            claims = screen.unapproved_claims(draft) if hasattr(screen, "unapproved_claims") else []
            if claims:
                ids = ",".join(c["id"] for c in claims)
                ledger.review(item_id, verdict="kill", reviewed_by="screen", kill_reason=f"claim:{ids}")
                return RouteResult(item_id, "fast_lane", "blocked_screen", reason=f"draft unapproved claim:{ids}")

        # variation — don't fire near-duplicate replies
        if too_similar(draft, list(recent_replies), cfg.variation_threshold):
            ledger.review(item_id, verdict="kill", reviewed_by="variation", kill_reason="low_variation")
            return RouteResult(item_id, "fast_lane", "blocked_variation", reason="too similar to a recent reply")

        return _card_it(item, draft, now, cfg, ledger, card_factory)

    # kind == trend_post
    draft = item.get("body") or drafter("trend_post", item)
    return _card_it(item, draft, now, cfg, ledger, card_factory)


def _card_it(item, draft, now, cfg, ledger, card_factory) -> RouteResult:
    ledger.set_draft(item["id"], body=draft, link_url=item.get("link_url"),
                     link_place=item.get("link_place", "none"))
    ledger.submit_for_review(item["id"], actor="agent")
    item = {**item, "awaiting_review_at": now.isoformat()}   # SLA clock starts now
    card = card_factory(item, draft=draft, now=now, sla_minutes=cfg.sla_minutes) if card_factory else None
    return RouteResult(item["id"], "fast_lane", "carded",
                       reason="drafted, submitted, card built", card=card, draft=draft)
