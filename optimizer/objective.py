"""optimizer/objective.py — the north-star the optimizer reasons about.

Objective = engagement delivered PER UNIT of human approval effort. Effort rises
with approval latency, kill rate, and edit rate — so a strategy that wins more
engagement but burns the human's review time/trust scores lower. The optimizer
proposes changes expected to raise this ratio; it never optimizes raw engagement
in isolation (that's how you get a kill-rate spiral).

Pure + deterministic; the optimizer and any eval harness share it.
"""
from __future__ import annotations

from dataclasses import dataclass

# effort weights — drafts that get killed/edited or sit waiting cost real human time
LATENCY_DIVISOR = 600.0   # seconds of avg approval per +1 effort unit
KILL_WEIGHT = 2.0         # a killed draft is wasted review effort
EDIT_WEIGHT = 1.0         # an edited draft cost some rework


@dataclass
class Objective:
    score: float                  # engagement per effort unit
    engagement: float
    effort_units: float
    avg_approval_seconds: float
    kill_rate: float
    edit_rate: float


def effort_units(hitl: dict) -> float:
    avg = float(hitl.get("avg_approval_seconds") or 0)
    kr = float(hitl.get("kill_rate") or 0)
    er = float(hitl.get("edit_rate") or 0)
    return round(1.0 + avg / LATENCY_DIVISOR + KILL_WEIGHT * kr + EDIT_WEIGHT * er, 4)


def objective_score(engagement_total: float, hitl: dict) -> Objective:
    eu = effort_units(hitl)
    return Objective(
        score=round(float(engagement_total) / eu, 2),
        engagement=float(engagement_total),
        effort_units=eu,
        avg_approval_seconds=float(hitl.get("avg_approval_seconds") or 0),
        kill_rate=float(hitl.get("kill_rate") or 0),
        edit_rate=float(hitl.get("edit_rate") or 0),
    )
