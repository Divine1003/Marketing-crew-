"""dashboard/console_data.py — the ops-console view-model.

Assembles everything the desktop console shows: the scoreboard (actual vs target
per metric), the attention band (items awaiting review, SLA hero first), the
activity stream (content_event), HITL health (latency/kill/edit from the audit
log), and impact (top posts). `assemble()` is pure (testable offline);
`from_ledger()` wires the live reads. The mobile approval surface is F's bot —
this is the read-only desktop monitor.
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone

import metrics as M

DEFAULT_SLA_MINUTES = 30   # fast-lane reply SLA hard limit (confirm §8.4; target 15)


def _parse(ts) -> datetime | None:
    if not ts:
        return None
    if isinstance(ts, datetime):
        return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def attention_band(items: list[dict], now: datetime, sla_minutes: int = DEFAULT_SLA_MINUTES) -> list[dict]:
    out = []
    for it in items:
        waited = _parse(it.get("awaiting_review_at"))
        mins = round((now - waited).total_seconds() / 60) if waited else None
        out.append({
            "id": it.get("id"), "kind": it.get("kind"), "platform": it.get("platform"),
            "lane": it.get("lane"), "minutes_waiting": mins,
            "over_sla": (mins is not None and mins > sla_minutes),
            "sla_minutes": sla_minutes,
        })
    out.sort(key=lambda r: (-(r["minutes_waiting"] or -1)))   # most overdue first
    return out


def impact(snapshots: list[dict], limit: int = 5) -> list[dict]:
    latest = M.latest_per_item(snapshots)
    ranked = sorted(latest, key=lambda s: M.engagement(s), reverse=True)[:limit]
    return [{"content_item_id": s["content_item_id"], "platform": s.get("platform"),
             "engagement": M.engagement(s), "reach": int(s.get("reach") or 0),
             "impressions": int(s.get("impressions") or 0)} for s in ranked]


def assemble(*, rollups, targets, items, events, snapshots,
             now: datetime | None = None, sla_minutes: int = DEFAULT_SLA_MINUTES) -> dict:
    now = now or datetime.now(timezone.utc)
    awaiting = [i for i in items if i.get("status") == "awaiting_review"]
    return {
        "generated_at": now.isoformat(),
        "scoreboard": [asdict(s) for s in M.scoreboard(rollups, targets)],
        "attention": attention_band(awaiting, now, sla_minutes),
        "activity": M.activity_stream(events),
        "hitl": M.hitl_health(items),
        "impact": impact(snapshots),
    }


def from_ledger(ledger, brand_id: str, period_start: str, period_end: str,
                now: datetime | None = None, sla_minutes: int = DEFAULT_SLA_MINUTES) -> dict:
    snaps = ledger.snapshots_in_period(brand_id, period_start, period_end)
    rollups = M.rollup_post_metrics(snaps, period_start, period_end)
    targets = ledger.targets(brand_id)
    attention = ledger.attention_items(brand_id)
    events = ledger.recent_events(brand_id)
    now = now or datetime.now(timezone.utc)
    hitl = ledger.hitl_health(brand_id)        # authoritative DB version
    return {
        "generated_at": now.isoformat(),
        "scoreboard": [asdict(s) for s in M.scoreboard(rollups, targets)],
        "attention": attention_band(attention, now, sla_minutes),
        "activity": events,
        "hitl": hitl,
        "impact": impact(snaps),
    }
