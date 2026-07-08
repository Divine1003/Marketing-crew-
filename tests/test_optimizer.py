#!/usr/bin/env python3
"""tests/test_optimizer.py — Stream H offline acceptance (no network, no DB).

Acceptance: proposals cite the metric they target; change-count is capped;
guardrail breach suppresses growth proposals; nothing auto-applies without
approval. Plus the objective penalty (engagement per approval effort), off-limits
enforcement, the apply round-trip, and the weekly artifact.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "optimizer"))

from objective import effort_units, objective_score          # noqa: E402
from propose import OFF_LIMITS, OptimizerConfig, Proposal, propose, _is_off_limits  # noqa: E402
import apply as apply_mod                                     # noqa: E402
import report as report_mod                                   # noqa: E402

PASS = FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print(f"  ok    {name}")
    else:
        FAIL += 1; print(f"  FAIL  {name}  {detail}")


def row(metric, platform, target, actual, status, guard=False, pct=None):
    return {"metric": metric, "platform": platform, "target": target, "actual": actual,
            "status": status, "is_guardrail": guard, "pct": pct}


GOOD_HITL = {"avg_approval_seconds": 120, "kill_rate": 0.05, "edit_rate": 0.05}


# ── objective ────────────────────────────────────────────────────────────────
def test_objective_penalizes_effort():
    high = objective_score(1000, {"avg_approval_seconds": 60, "kill_rate": 0.0, "edit_rate": 0.0})
    low = objective_score(1000, {"avg_approval_seconds": 1200, "kill_rate": 0.4, "edit_rate": 0.2})
    check("objective: same engagement scores lower with more kills/latency", high.score > low.score,
          f"{high.score} vs {low.score}")
    check("objective: effort_units rises with kill rate + latency",
          effort_units({"kill_rate": 0.4, "avg_approval_seconds": 1200, "edit_rate": 0.2})
          > effort_units({"kill_rate": 0.0, "avg_approval_seconds": 60}))


# ── proposals: citations, cap, recommend-only ────────────────────────────────
def test_proposals_cite_and_cap():
    sb = [
        row("reach", "linkedin", 40000, 20000, "behind"),
        row("engagement_rate", "linkedin", 0.040, 0.028, "behind"),
        row("follower_growth", "linkedin", 150, 60, "behind"),
        row("conversions", None, 12, 4, "behind"),
        row("link_clicks", "x", 100, 30, "behind"),
        row("unfollow_rate", None, 0.020, 0.011, "on_track", guard=True),
    ]
    props = propose(sb, GOOD_HITL, config=OptimizerConfig(max_proposals=3))
    check("proposals: capped at max_proposals", len(props) <= 3, str(len(props)))
    check("proposals: each cites its target metric + evidence",
          all(p.target_metric and p.evidence and p.target_metric in p.evidence.replace('_', '_') for p in props))
    check("proposals: each references a real metric in evidence",
          all(p.target_metric in p.evidence for p in props), [p.evidence for p in props])
    check("proposals: recommend-only (status proposed)", all(p.status == "proposed" for p in props))
    check("proposals: no off-limits lever", all(p.lever not in OFF_LIMITS for p in props))


# ── guardrail breach suppresses growth ───────────────────────────────────────
def test_guardrail_suppresses_growth():
    sb = [
        row("reach", "linkedin", 40000, 20000, "behind"),            # first lever 'time' = growth
        row("engagement_rate", "linkedin", 0.040, 0.028, "behind"),  # first lever 'hook' = quality
        row("negative_sentiment", None, 0.10, 0.13, "breach", guard=True),
    ]
    props = propose(sb, GOOD_HITL, config=OptimizerConfig(max_proposals=5))
    check("guardrail: no growth proposals when a guardrail is breached",
          all(p.kind != "growth" for p in props), [(p.lever, p.kind) for p in props])
    check("guardrail: a stabilize proposal targets the breached metric",
          any(p.target_metric == "negative_sentiment" for p in props))


def test_no_breach_allows_growth():
    sb = [row("reach", "linkedin", 40000, 20000, "behind"),
          row("unfollow_rate", None, 0.020, 0.010, "on_track", guard=True)]
    props = propose(sb, GOOD_HITL, config=OptimizerConfig(max_proposals=5))
    check("no-breach: growth proposals allowed", any(p.kind == "growth" for p in props))


def test_hitl_quality_proposal():
    sb = [row("reach", "linkedin", 40000, 39000, "on_track")]   # no gaps
    props = propose(sb, {"kill_rate": 0.35, "avg_approval_seconds": 200, "edit_rate": 0.1})
    check("hitl: high kill rate yields a quality proposal citing kill_rate",
          any(p.target_metric == "kill_rate" for p in props), [p.target_metric for p in props])


def test_off_limits_guard():
    check("off-limits: lever name caught", _is_off_limits("budget", "raise budget", OFF_LIMITS))
    check("off-limits: hypothesis text caught", _is_off_limits("cadence", "raise the reply cap to 12", OFF_LIMITS))
    check("off-limits: normal proposal passes", not _is_off_limits("hook", "sharpen the opening hook", OFF_LIMITS))


# ── apply: explicit-approval only, audited ───────────────────────────────────
def test_apply_is_opt_in_and_audited():
    strat = apply_mod.empty_strategy()
    p = Proposal("P1", "hook", "quality", "engagement_rate", "linkedin",
                 "Sharper opening hook", "engagement_rate ... vs target", "increase engagement_rate", 1.0)
    updated = apply_mod.apply_proposal(strat, p, approved_by="tobi")
    check("apply: original strategy unchanged (pure)", strat["version"] == 0 and not strat["applied"])
    check("apply: version bumped + lever recorded",
          updated["version"] == 1 and updated["levers"]["hook"]["metric"] == "engagement_rate")
    check("apply: audit trail records approver", updated["applied"][0]["approved_by"] == "tobi")

    bad = Proposal("PX", "budget", "growth", "reach", None, "spend more", "x", "up", 1.0)
    try:
        apply_mod.apply_proposal(strat, bad, approved_by="x"); ok = False
    except ValueError:
        ok = True
    check("apply: refuses off-limits lever", ok)


# ── report artifact ──────────────────────────────────────────────────────────
def test_report_artifact():
    sb = [row("reach", "linkedin", 40000, 20000, "behind")]
    props = propose(sb, GOOD_HITL)
    obj = objective_score(8200, GOOD_HITL)
    with tempfile.TemporaryDirectory() as d:
        res = report_mod.build_report(props, obj, period_label="2026-W27", out_dir=d)
        md = Path(res["md"]).read_text()
        check("report: md written with objective + recommend-only note",
              "Objective" in md and "Recommend-only" in md)
        check("report: proposal citation present", any(p.evidence in md for p in props))
        check("report: json emitted", Path(res["json"]).exists())


def main() -> int:
    print("Stream H — optimizer offline acceptance\n")
    print("objective:"); test_objective_penalizes_effort()
    print("proposals:"); test_proposals_cite_and_cap(); test_guardrail_suppresses_growth()
    test_no_breach_allows_growth(); test_hitl_quality_proposal(); test_off_limits_guard()
    print("apply:"); test_apply_is_opt_in_and_audited()
    print("report:"); test_report_artifact()
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
