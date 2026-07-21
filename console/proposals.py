"""console/proposals.py — the canon-proposal inbox (Stream C).

An agent proposes a change to canon; the proposal sits in the inbox until an admin approves it.
Approving applies the change (as admin) and writes an audit record. Rejecting leaves canon untouched.
There is no code path where an agent's proposal writes canon on its own.

`apply_fn(ledger, admin_actor)` is the concrete write to run on approval — a console/canon.py call.
The proposal carries the human-readable diff; apply_fn carries the actual mutation, run only after
an admin says yes.
"""
from __future__ import annotations

from auth import require_admin, AuthError


def submit_proposal(ledger, actor, *, target: str, diff: str, rationale: str | None = None) -> str:
    """Any agent (or person) may propose. No admin required to PROPOSE — only to approve."""
    handle = (actor or {}).get("handle") or (actor or {}).get("role") or "agent"
    return ledger.add_canon_proposal(target=target, diff=diff, proposed_by=handle, rationale=rationale)


def list_pending(ledger) -> list[dict]:
    return ledger.list_canon_proposals(status="pending")


def approve_proposal(ledger, actor, proposal_id, apply_fn) -> None:
    """Admin approves: apply the change, mark the proposal approved, write an audit record."""
    require_admin(actor)
    p = ledger.get_canon_proposal(proposal_id)
    if not p:
        raise AuthError(f"no proposal {proposal_id!r}")
    if p.get("status") != "pending":
        raise AuthError(f"proposal {proposal_id!r} is already {p.get('status')}")
    apply_fn(ledger, actor)                     # the actual canon write, run as admin
    ledger.resolve_canon_proposal(proposal_id, status="approved", reviewed_by=actor.get("role"))
    ledger.add_audit(action="approve_proposal", target=p["target"], by=actor.get("role"))


def reject_proposal(ledger, actor, proposal_id, *, reason: str) -> None:
    """Admin rejects: canon is untouched, the reason is recorded."""
    require_admin(actor)
    p = ledger.get_canon_proposal(proposal_id)
    if not p:
        raise AuthError(f"no proposal {proposal_id!r}")
    ledger.resolve_canon_proposal(proposal_id, status="rejected", reviewed_by=actor.get("role"))
    ledger.add_audit(action="reject_proposal", target=p["target"], by=actor.get("role"), note=reason)
