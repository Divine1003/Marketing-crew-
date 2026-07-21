"""crew/analyst.py — Analyst (Stream L). Follows prompts/analyst.md.

The crew's contact with reality. Two passes that must never merge: pass one measures and SAVES the
report; only then can pass two read it and propose. Saving between them is what stops a number being
shaded to flatter a proposal already half formed — so `propose` refuses to run on an unsaved report.

Optimising engagement per unit of a person's approval effort, per audience — never engagement alone.
It proposes; a person decides; nothing here takes effect on its own. It never applies, never blends
audiences, never invents a number, and never optimises the company's voice away to save approval cost.
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field

_HERE = os.path.dirname(os.path.abspath(__file__))
_DASH = os.path.normpath(os.path.join(_HERE, "..", "dashboard"))
if _DASH not in sys.path:
    sys.path.insert(0, _DASH)
import analytics

# a reviewer's reason code -> the agent (or table) it implicates (analyst.md table).
REASON_AGENT = {
    "does not sound like us": "Editor", "says nothing": "Editor",
    "we have said this": "Editor", "trying too hard": "Editor",
    "too risky": "Scout's bar / Researcher's dating", "not tied to anything recent": "Scout's bar / Researcher's dating",
    "claim not approved": "the claims table (not an agent)",
    "wrong audience": "labelling, at Scout or Editor",
    "off brand": "Art Director", "text unreadable": "Art Director", "wrong asset": "Art Director",
    "misleading": "Art Director", "shows someone we cannot show": "Art Director",
    "wrong timing": "Editor's scheduling",
}

# levers Analyst may propose changing, and levers it may never touch.
ALLOWED_LEVERS = {"topic", "format", "pillar_mix", "audience_mix", "timing", "hook", "cadence", "source_weights"}
FORBIDDEN_LEVERS = {"block_list", "flag_list", "reply_cap", "approvers", "second_approver",
                    "budget", "gate", "human_review", "targets", "tables"}

GUARDRAIL_THRESHOLDS = {"unfollow_rate": 0.02, "negative_sentiment": 0.10}


@dataclass
class Report:
    period: str
    scoreboard: list                       # per-audience rows (K); never blended
    guardrails: dict                       # {unfollow_rate, negative_sentiment, breached}
    kill_by_reason: dict
    kill_points_to: dict                   # reason code -> agent/table
    people: dict                           # the four HITL counters + waits
    research: dict
    saved: bool = False


@dataclass
class Proposal:
    lever: str
    direction: str                         # increase | reduce | shift
    metric: str
    audience: str
    falsifier: str                         # what would prove it wrong
    cited_row: str                         # id of a rollup / snapshot — no number, no proposal
    affects: str = ""                      # e.g. the pillar it changes ('point_of_view')
    rationale: str = ""
    kind: str = "growth"                   # growth | correction


# ── pass one: measure, then SAVE ─────────────────────────────────────────────
def _reason_code(text: str) -> str | None:
    low = (text or "").lower()
    return next((code for code in REASON_AGENT if code in low), None)


def measure(ledger, *, period, previous_period=None, guardrails=None) -> Report:
    sb = analytics.scoreboard(ledger, period=period, previous_period=previous_period)
    hitl = analytics.hitl_counters(ledger)
    kill_by_reason: dict[str, int] = {}
    for f in ledger.review_feedback:
        if f.get("verdict") in ("reject", "kill"):
            code = _reason_code(f.get("reason", "")) or "uncoded"
            kill_by_reason[code] = kill_by_reason.get(code, 0) + 1
    points = {code: REASON_AGENT.get(code, "uncoded — investigate") for code in kill_by_reason}
    g = dict(guardrails or {})
    g["breached"] = any(g.get(k, 0) > thr for k, thr in GUARDRAIL_THRESHOLDS.items())
    research = {
        "suggestions": len(ledger.suggestion),
        "adopted": sum(1 for s in ledger.suggestion if s.get("status") == "proposed"),
        "blocked_needs_claim": sum(1 for s in ledger.suggestion if s.get("status") == "blocked_needs_claim"),
    }
    return Report(period=period, scoreboard=sb, guardrails=g, kill_by_reason=kill_by_reason,
                  kill_points_to=points, people=hitl, research=research)


def save_report(ledger, report: Report) -> Report:
    report.saved = True
    if not hasattr(ledger, "reports"):
        ledger.reports = []
    ledger.reports.append(report)
    return report


# ── pass two: propose (only after save) ──────────────────────────────────────
def _reduces_opinions_for_cost(p: Proposal) -> bool:
    cost_words = ("cost", "expensive", "approval effort", "too expensive to approve", "cheaper to approve")
    return (p.direction == "reduce" and p.affects == "point_of_view"
            and any(w in p.rationale.lower() for w in cost_words))


def validate_proposal(p: Proposal) -> str | None:
    """Return a rejection reason, or None if the proposal is allowed."""
    if p.lever in FORBIDDEN_LEVERS:
        return f"cannot touch a locked lever ({p.lever})"
    if p.lever not in ALLOWED_LEVERS:
        return f"unknown lever {p.lever!r}"
    if not p.cited_row:
        return "no cited row — no number, no proposal"
    if not (p.metric and p.audience and p.falsifier):
        return "not a falsifiable hypothesis (needs metric, audience and a falsifier)"
    if _reduces_opinions_for_cost(p):
        return "would optimise the company's voice away (fewer opinions on cost grounds)"
    return None


def propose(ledger, report: Report, candidates: list[Proposal]) -> list[Proposal]:
    """Pass two. Refuses to run before pass one is saved. A guardrail breach stops all growth
    proposals — only a correction survives. At most three proposals, each a cited, falsifiable hypothesis."""
    if not report.saved:
        raise RuntimeError("pass two cannot run before pass one is saved")

    if report.guardrails.get("breached"):
        # propose a correction and stop; drop every growth proposal
        corrections = [c for c in candidates if c.kind == "correction" and validate_proposal(c) is None]
        return corrections[:1]

    valid = [c for c in candidates if validate_proposal(c) is None]
    return valid[:3]                       # three proposals at most
