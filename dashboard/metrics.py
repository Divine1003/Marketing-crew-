"""dashboard/metrics.py — pure metric computation (no DB, deterministic).

The DB-side SQL lives in rollups.sql; these functions are the same logic in
Python so the dashboard's correctness is unit-testable offline and reused by the
console assembler. Determinism is what makes ingestion idempotent: rollups are a
pure function of the latest snapshot per item, so re-running yields identical
metric_rollup rows.
"""
from __future__ import annotations

from dataclasses import dataclass

# metrics derivable from per-post performance_snapshot vs. supplied account-level
POST_METRICS = {"reach", "impressions", "engagement_rate", "link_clicks"}
ACCOUNT_METRICS = {"follower_growth", "inbound_dms", "conversions",
                   "unfollow_rate", "negative_sentiment"}
GUARDRAILS = {"unfollow_rate", "negative_sentiment"}   # ceilings, not floors


@dataclass(frozen=True)
class RollupRow:
    platform: str | None      # None = group-level
    metric: str
    actual_value: float
    period_start: str
    period_end: str


@dataclass
class ScoreRow:
    metric: str
    platform: str | None
    target: float
    actual: float
    pct: float                # actual / target (for guardrails: target / actual)
    status: str               # ahead | on_track | behind | breach
    is_guardrail: bool


def engagement(snap: dict) -> int:
    return sum(int(snap.get(k) or 0) for k in ("likes", "comments", "shares", "saves"))


def engagement_rate(snaps: list[dict]) -> float:
    denom = sum(int(s.get("impressions") or s.get("reach") or 0) for s in snaps)
    if denom <= 0:
        return 0.0
    return round(sum(engagement(s) for s in snaps) / denom, 4)


def latest_per_item(snapshots: list[dict]) -> list[dict]:
    """Keep only the newest snapshot per content_item (by fetched_at). Makes the
    rollup idempotent under repeated ingestion of the same period."""
    best: dict[str, dict] = {}
    for s in snapshots:
        iid = s["content_item_id"]
        if iid not in best or str(s.get("fetched_at", "")) > str(best[iid].get("fetched_at", "")):
            best[iid] = s
    return list(best.values())


def rollup_post_metrics(snapshots: list[dict], period_start: str, period_end: str) -> list[RollupRow]:
    """Aggregate post-level snapshots into per-platform actuals. Deterministic."""
    snaps = latest_per_item(snapshots)
    by_plat: dict[str, list[dict]] = {}
    for s in snaps:
        by_plat.setdefault(s["platform"], []).append(s)

    rows: list[RollupRow] = []
    for plat, items in sorted(by_plat.items()):
        rows.append(RollupRow(plat, "reach", float(sum(int(s.get("reach") or 0) for s in items)), period_start, period_end))
        rows.append(RollupRow(plat, "impressions", float(sum(int(s.get("impressions") or 0) for s in items)), period_start, period_end))
        rows.append(RollupRow(plat, "link_clicks", float(sum(int(s.get("link_clicks") or 0) for s in items)), period_start, period_end))
        rows.append(RollupRow(plat, "engagement_rate", engagement_rate(items), period_start, period_end))
    return rows


def scoreboard(rollups: list[RollupRow], targets: list[dict]) -> list[ScoreRow]:
    """Join actuals to active targets. Guardrails are ceilings (lower is better)."""
    actual = {(r.platform, r.metric): r.actual_value for r in rollups}
    out: list[ScoreRow] = []
    for t in targets:
        plat = t.get("platform")
        plat = None if plat in (None, "group") else plat
        metric = t["metric"]
        tgt = float(t["target_value"])
        is_guard = bool(t.get("is_guardrail") or metric in GUARDRAILS)
        act = actual.get((plat, metric))
        if act is None:
            out.append(ScoreRow(metric, plat, tgt, 0.0, 0.0, "behind" if not is_guard else "on_track", is_guard))
            continue
        if is_guard:
            pct = round(tgt / act, 3) if act > 0 else 99.0      # headroom under the ceiling
            status = "breach" if act > tgt else "on_track"
        else:
            pct = round(act / tgt, 3) if tgt > 0 else 0.0
            status = "ahead" if pct >= 1.0 else ("on_track" if pct >= 0.8 else "behind")
        out.append(ScoreRow(metric, plat, tgt, round(act, 4), pct, status, is_guard))
    return out


def hitl_health(items: list[dict]) -> dict:
    """Approval latency / kill rate / edit rate from the item audit columns.
    Mirrors ledger.hitl_health so the console can be tested without a DB."""
    reviewed = [i for i in items if i.get("verdict")]
    n = len(reviewed) or 1
    kills = sum(1 for i in reviewed if i.get("verdict") == "kill")
    edits = sum(1 for i in reviewed if i.get("was_edited"))
    secs = [i["approval_seconds"] for i in reviewed if i.get("approval_seconds") is not None]
    return {
        "avg_approval_seconds": round(sum(secs) / len(secs)) if secs else None,
        "kill_rate": round(kills / n, 3),
        "edit_rate": round(edits / n, 3),
        "reviewed": len(reviewed),
    }


def activity_stream(events: list[dict], limit: int = 20) -> list[dict]:
    """Most-recent content_event rows, newest first."""
    return sorted(events, key=lambda e: str(e.get("at", "")), reverse=True)[:limit]
