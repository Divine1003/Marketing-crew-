"""surfaces/approvals.py — the two-approver rule (Stream I).

Two approvers, split by function (decisions.md §1): the first owns throughput, the second owns risk.
A regulatory / flagged item (`second_approver_required`) cannot ship on one approval — it needs a
throughput approval AND a risk approval, from two different people. Silence is never approval: an
unanswered second approval expires, loudly, and is counted.

Approving marks nothing posted — it moves the item to `approved`/`awaiting_second`, never `posted`.
A person still has to post it (see surfaces/review_screen.confirm_posted).
"""
from __future__ import annotations

from datetime import datetime

APPROVER_ROLES = {"first", "second", "admin"}


class NotAnApprover(Exception):
    pass


def is_shippable(ledger, item_id) -> bool:
    it = ledger.content_item[item_id]
    apprs = ledger.approvals_for(item_id)
    if not apprs:
        return False
    if not it.get("second_approver_required"):
        return any(a["role"] in ("first", "admin") for a in apprs)
    throughput = any(a["role"] in ("first", "admin") for a in apprs)
    risk = any(a["role"] in ("second", "admin") for a in apprs)
    people = {a["by"] for a in apprs}
    return throughput and risk and len(people) >= 2


def approve(ledger, item_id, actor) -> str:
    """Record an approval and set the item's state. Never posts."""
    role = (actor or {}).get("role")
    if role not in APPROVER_ROLES:
        raise NotAnApprover(f"{role!r} may not approve")
    ledger.record_approval(item_id, by=actor.get("handle", role), role=role)
    if is_shippable(ledger, item_id):
        ledger.set_item_state(item_id, "approved")
        return "approved"
    ledger.set_item_state(item_id, "awaiting_second")     # regulatory item, one approval so far
    return "awaiting_second"


def expire_unanswered_second(ledger, item_id, *, now: datetime, deadline: datetime):
    """A second approval nobody answered by `deadline` expires and is counted."""
    it = ledger.content_item[item_id]
    if it.get("second_approver_required") and not is_shippable(ledger, item_id) and now >= deadline:
        ledger.set_item_state(item_id, "expired")
        return ledger.bump_counter("second_approval_expired")
    return None
