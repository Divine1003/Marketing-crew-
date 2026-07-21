"""surfaces/fastlane.py — the fast-lane card, on Telegram AND the web app (Stream I).

Telegram is a client, not a second inbox. Every card exists in both surfaces with the same state,
because state lives in the ledger and nowhere else. Approve, edit, reject and paste-a-link all work
in either, and produce the SAME row. The card carries the SLA countdown, why-now, why it is flagged,
the on-duty name, and a link to the post being replied to.
"""
from __future__ import annotations

from datetime import datetime

import approvals

SLA_MINUTES = 30                         # decisions.md §3
NUDGES_MIN = [10, 20, 30]                # then escalate to the second approver by name


def sla_remaining(surfaced_at: datetime, now: datetime, sla_minutes: int = SLA_MINUTES) -> int:
    return sla_minutes - int((now - surfaced_at).total_seconds() // 60)


def nudges_due(elapsed_min: int) -> tuple[list[int], bool]:
    """Which nudges have fired, and whether to escalate to the second approver by name (at 30)."""
    return [m for m in NUDGES_MIN if elapsed_min >= m], elapsed_min >= 30


def card(ledger, item_id, *, now: datetime, on_duty: str, sla_minutes: int = SLA_MINUTES) -> dict:
    it = ledger._require(item_id)
    return {
        "item_id": item_id,
        "sla_remaining": sla_remaining(it.get("surfaced_at", now), now, sla_minutes),
        "on_duty": on_duty,
        "original_post_link": it.get("target_post_url"),
        "why_now": it.get("why_now"),
        "risk_note": it.get("risk_note"),
        "state": it.get("state"),
    }


def act(ledger, item_id, action, *, by: str, surface: str, actor_role: str = "first",
        posted_url: str | None = None, new_text: str | None = None):
    """Apply an action from EITHER surface to the one ledger row. surface is recorded but does not
    change where state lives — Telegram and web mutate the same content_item."""
    it = ledger._require(item_id)
    it["last_action"] = {"action": action, "by": by, "surface": surface}
    if action == "approve":
        return approvals.approve(ledger, item_id, {"role": actor_role, "handle": by})
    if action == "reject":
        ledger.add_review_feedback(item_id, scope="post", verdict="reject", reason="fast-lane reject",
                                   actor_handle=by)
        ledger.set_item_state(item_id, "killed")
        return "killed"
    if action == "edit":
        it["draft"] = new_text
        return "edited"
    if action == "link":                 # a reply lives in a stranger's thread; paste the URL
        ledger.record_posted(item_id, posted_url=posted_url, by=by)
        return "posted"
    raise ValueError(f"unknown fast-lane action {action!r}")
