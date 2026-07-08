"""optimizer/apply.py — apply an APPROVED proposal into next week's drafting config.

Recommend-only means nothing here runs automatically: apply_proposal is invoked
only when a human approves a proposal. It records the change into a strategy
config the drafter reads next week, bumps the version, and keeps an audit trail.
Off-limits levers are refused defensively even if one slipped through.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from propose import OFF_LIMITS, Proposal


def empty_strategy() -> dict:
    return {"version": 0, "levers": {}, "applied": []}


def load_strategy(path: str | Path) -> dict:
    p = Path(path)
    return json.loads(p.read_text()) if p.exists() else empty_strategy()


def save_strategy(strategy: dict, path: str | Path) -> None:
    Path(path).write_text(json.dumps(strategy, indent=2))


def apply_proposal(strategy: dict, proposal: Proposal, *, approved_by: str,
                   now: datetime | None = None) -> dict:
    """Return a NEW strategy with the approved proposal folded in. Pure; caller saves."""
    if proposal.lever in OFF_LIMITS:
        raise ValueError(f"refusing off-limits lever {proposal.lever!r}")
    now = now or datetime.now(timezone.utc)
    s = json.loads(json.dumps(strategy))   # deep copy
    s["version"] = int(s.get("version", 0)) + 1
    s.setdefault("levers", {})[proposal.lever] = {
        "metric": proposal.target_metric,
        "note": proposal.hypothesis,
        "platform": proposal.platform,
    }
    s.setdefault("applied", []).append({
        "proposal_id": proposal.id, "lever": proposal.lever,
        "target_metric": proposal.target_metric, "hypothesis": proposal.hypothesis,
        "approved_by": approved_by, "approved_at": now.isoformat(),
    })
    return s
