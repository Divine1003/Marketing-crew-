"""surfaces/fastlane_bot/card.py — the mobile fast-lane approval card.

A card is what a human sees on their phone for a time-sensitive reactive item: the
draft, the original-post link (for replies), and an SLA countdown. Approve/edit/kill
come back through bot.apply_card_action. Directory is `fastlane_bot` (underscore)
for importability — noted in the run-state.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone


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


@dataclass
class Card:
    card_id: str
    item_id: str
    kind: str                       # trend_post | reply
    platform: str
    draft: str
    sla_deadline: str               # ISO
    sla_minutes: int
    original_post_link: str | None = None   # replies only
    relevance: float | None = None
    risk: float | None = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


def make_card(item: dict, *, draft: str, now: datetime, sla_minutes: int) -> Card:
    start = _parse(item.get("awaiting_review_at")) or now
    deadline = start + timedelta(minutes=sla_minutes)
    return Card(
        card_id=f"card-{item['id']}", item_id=item["id"], kind=item["kind"],
        platform=item.get("platform") or "", draft=draft,
        sla_deadline=deadline.isoformat(), sla_minutes=sla_minutes,
        original_post_link=item.get("target_post_url") if item["kind"] == "reply" else None,
        relevance=item.get("relevance"), risk=item.get("risk"),
    )


def sla_remaining_minutes(card: Card, now: datetime) -> int:
    dl = _parse(card.sla_deadline)
    return round((dl - now).total_seconds() / 60) if dl else 0


def render_text(card: Card, now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    rem = sla_remaining_minutes(card, now)
    clock = f"{rem} min left" if rem >= 0 else f"OVERDUE by {-rem} min"
    lines = [
        f"⚡ {card.kind.replace('_', ' ').upper()} · {card.platform} · SLA {clock}",
        "",
        card.draft,
    ]
    if card.original_post_link:
        lines += ["", f"↳ replying to: {card.original_post_link}"]
    lines += ["", "Reply: [approve] post it · [edit] revise · [kill] drop (needs reason)"]
    return "\n".join(lines)
