"""surfaces/pack_index/review.py — the decision round-trip.

The Floor-1 surface shows the staging index; a human's verdict on a row comes
back through here and is written to the ledger as the right status transition +
content_event. No API posting — humans use native composers; this only records
what they decided.

Directory is `pack_index` (underscore) not the plan's `pack-index` so it imports
as a Python module — noted in the run-state.
"""
from __future__ import annotations

from dataclasses import dataclass

VALID_ACTIONS = {"approve", "edit", "kill", "schedule", "posted"}


@dataclass
class Decision:
    action: str                       # approve | edit | kill | schedule | posted
    reviewed_by: str = "ops"
    kill_reason: str | None = None    # required when action == 'kill'
    scheduled_for: str | None = None  # required when action == 'schedule'
    edited: bool = False
    external_post_id: str | None = None


def submit_pack_for_review(ledger, item_ids: list[str], actor: str = "agent") -> None:
    """Move freshly-assembled drafts (Stream D) to awaiting_review so the SLA clock starts."""
    for iid in item_ids:
        ledger.submit_for_review(iid, actor=actor)


def apply_decision(ledger, item_id: str, decision: Decision) -> str:
    """Apply one surface decision to the ledger. Returns the resulting status."""
    a = decision.action
    if a not in VALID_ACTIONS:
        raise ValueError(f"unknown action {a!r}; expected one of {sorted(VALID_ACTIONS)}")

    if a in ("approve", "edit", "kill"):
        if a == "kill" and not (decision.kill_reason and decision.kill_reason.strip()):
            raise ValueError("kill requires a kill_reason (killed rows are retained with reason)")
        ledger.review(item_id, verdict=a, reviewed_by=decision.reviewed_by,
                      edited=decision.edited, kill_reason=decision.kill_reason)
        return {"approve": "approved", "edit": "approved", "kill": "killed"}[a]

    if a == "schedule":
        if not decision.scheduled_for:
            raise ValueError("schedule requires scheduled_for")
        ledger.schedule(item_id, decision.scheduled_for, actor="human", actor_id=decision.reviewed_by)
        return "scheduled"

    # posted — human confirms they posted via the native composer
    ledger.mark_posted(item_id, external_post_id=decision.external_post_id,
                       actor="human", actor_id=decision.reviewed_by)
    return "posted"
