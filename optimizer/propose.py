"""optimizer/propose.py — weekly, bounded, recommend-only proposals.

Compares the scoreboard (actual vs target, from Stream G) against the gaps and the
HITL signal, and emits a SMALL set of hypotheses on a bounded lever set —
topic / format / time / hook / cadence-in-range. Each proposal cites the metric it
targets. Hard rules:
  • guardrail breach → suppress GROWTH proposals (stabilize first)
  • never touch the off-limits levers: no-go list, reply cap, budget
  • nothing auto-applies — every proposal is status 'proposed' for human approval
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

OFF_LIMITS = ("reply_cap", "no_go", "budget")
GROWTH, QUALITY = "growth", "quality"

# metric → candidate (lever, kind, hypothesis) on the bounded action space
LEVER_MAP: dict[str, list[tuple[str, str, str]]] = {
    "reach": [
        ("time", GROWTH, "Shift posting to peak WAT windows (Tue–Thu mornings) to lift reach"),
        ("cadence", GROWTH, "Add one post/week within the agreed cadence range"),
        ("format", QUALITY, "Test document/carousel format, which historically out-reaches single images"),
    ],
    "engagement_rate": [
        ("hook", QUALITY, "Open with a sharper first-line hook or question"),
        ("format", QUALITY, "Shift the format mix toward carousels / short video"),
        ("topic", QUALITY, "Lean into the clinic-ops topics that over-index on engagement"),
    ],
    "follower_growth": [
        ("topic", GROWTH, "Run a recurring educational series to drive follows"),
        ("cadence", GROWTH, "Raise cadence within range on the best-performing platform"),
    ],
    "inbound_dms": [("hook", QUALITY, "Add a soft CTA inviting questions to DMs")],
    "conversions": [
        ("hook", QUALITY, "Tighten the CTA toward a single clear next step"),
        ("topic", QUALITY, "Feature outcome / case-study topics that convert"),
    ],
    "link_clicks": [("hook", QUALITY, "Make the link's value explicit in the first comment")],
}


@dataclass
class Proposal:
    id: str
    lever: str                 # topic|format|time|hook|cadence (+ quality)
    kind: str                  # growth | quality
    target_metric: str
    platform: str | None
    hypothesis: str
    evidence: str              # actual vs target — the citation
    expected_direction: str
    priority: float
    status: str = "proposed"   # recommend-only; never 'applied' here


@dataclass
class OptimizerConfig:
    max_proposals: int = 3
    kill_rate_threshold: float = 0.20
    latency_threshold_s: float = 1800.0
    off_limits: tuple = OFF_LIMITS


def _weight(targets, metric, platform) -> float:
    if not targets:
        return 1.0
    for t in targets:
        tp = t.get("platform")
        tp = None if tp in (None, "group") else tp
        if t.get("metric") == metric and tp == platform:
            return float(t.get("priority_weight", 1.0))
    return 1.0


def _is_off_limits(lever: str, text: str, off) -> bool:
    if lever in off:
        return True
    low = text.lower()
    return any(p in low for p in ("reply cap", "no-go", "no go list", "budget"))


def propose(scoreboard: list[dict], hitl: dict, *, targets: list[dict] | None = None,
            config: OptimizerConfig | None = None) -> list[Proposal]:
    cfg = config or OptimizerConfig()
    guardrail_breach = [r for r in scoreboard if r.get("is_guardrail") and r.get("status") == "breach"]

    # gaps: non-guardrail metrics behind target, by gap × priority
    gaps = []
    for r in scoreboard:
        if r.get("is_guardrail") or r.get("status") != "behind":
            continue
        tgt, act = float(r["target"]), float(r["actual"])
        gap = (tgt - act) / tgt if tgt else 0.0
        gaps.append((gap * _weight(targets, r["metric"], r["platform"]), gap, r))
    gaps.sort(key=lambda x: x[0], reverse=True)

    out: list[Proposal] = []
    n = 0

    def add(lever, kind, metric, platform, hypo, evidence, direction, prio):
        nonlocal n
        if _is_off_limits(lever, hypo, cfg.off_limits):
            return
        n += 1
        out.append(Proposal(f"P{n}", lever, kind, metric, platform, hypo, evidence, direction, round(prio, 4)))

    # guardrail stabilize FIRST (and growth gets suppressed below)
    for r in guardrail_breach:
        add("cadence", QUALITY, r["metric"], r["platform"],
            f"Ease cadence and favour lower-risk topics until {r['metric']} returns under target",
            f"{r['metric']} {float(r['actual']):.3f} over ceiling {float(r['target']):.3f}",
            f"reduce {r['metric']}", 99.0)

    # gap-driven proposals (best lever per gap, then fill)
    for prio, gap, r in gaps:
        for lever, kind, hypo in LEVER_MAP.get(r["metric"], []):
            add(lever, kind, r["metric"], r["platform"], hypo,
                f"{r['metric']} on {r['platform'] or 'group'}: {float(r['actual']):.4g} vs target {float(r['target']):.4g}",
                f"increase {r['metric']}", prio)
            break   # one lever per gap to keep the set small

    # HITL-driven quality proposals (objective: engagement per approval effort)
    if (hitl.get("kill_rate") or 0) >= cfg.kill_rate_threshold:
        add("quality", QUALITY, "kill_rate", None,
            "Study recent kills and tighten drafting toward what passes review",
            f"kill_rate {hitl.get('kill_rate'):.2f} ≥ {cfg.kill_rate_threshold:.2f}",
            "reduce kill_rate", 5.0)
    if (hitl.get("avg_approval_seconds") or 0) >= cfg.latency_threshold_s:
        add("time", QUALITY, "approval_latency", None,
            "Pre-batch fast-lane drafts earlier so reviews aren't rushed",
            f"avg approval {int(hitl.get('avg_approval_seconds'))}s ≥ {int(cfg.latency_threshold_s)}s",
            "reduce approval latency", 4.0)

    # guardrail breach suppresses GROWTH proposals
    if guardrail_breach:
        out = [p for p in out if p.kind != GROWTH]

    # dedup by (lever, metric, platform), then cap (few-at-a-time)
    seen, deduped = set(), []
    for p in sorted(out, key=lambda p: p.priority, reverse=True):
        key = (p.lever, p.target_metric, p.platform)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(p)
    return deduped[: cfg.max_proposals]


def to_dicts(proposals: list[Proposal]) -> list[dict]:
    return [asdict(p) for p in proposals]
