"""dashboard/analytics.py — analytics + console part two (Stream K).

Nightly ingestion of per-post numbers, rollups split by audience (never blended), the dashboards
(distance from target, change on last period), and the four HITL failure counters.

Post resolution is the careful part. A scheduled post on our own page has no public URL when it is
scheduled — one exists only once it publishes. So we find it AFTER its scheduled time by matching the
caption on our own public page (or a read-only analytics API once that access lands). We stop after a
set number of attempts and ASK A PERSON. A reply already carries its pasted link. A post we cannot
find says so — it never reports a zero.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

MAX_RESOLVE_ATTEMPTS = 5


# ── post resolution ──────────────────────────────────────────────────────────
def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").lower()).strip()


def _caption_match(item_copy: str, page_caption: str) -> bool:
    a, b = _norm(item_copy), _norm(page_caption)
    if not a or not b:
        return False
    return a[:40] == b[:40] or a in b or b in a


def resolve_post(ledger, item_id, *, now: datetime, public_page=None,
                 max_attempts: int = MAX_RESOLVE_ATTEMPTS) -> dict:
    """Find the live post for a content item. A reply uses its pasted link; a scheduled own-page post
    is matched by caption. After max_attempts with no match, say so and ask a person — never a zero."""
    it = ledger._require(item_id)
    if it.get("posted_url"):                       # a reply: the link was pasted at post time
        return {"status": "resolved", "external_post_id": it.get("external_post_id"), "via": "pasted_link"}
    if it.get("scheduled_for") and now < it["scheduled_for"]:
        return {"status": "too_early"}
    it["resolve_attempts"] = it.get("resolve_attempts", 0) + 1
    for post in (public_page or []):
        if _caption_match(it.get("copy", ""), post.get("caption", "")):
            ledger.attach_external_post_id(item_id, post["post_id"])
            return {"status": "resolved", "external_post_id": post["post_id"], "via": "caption_match"}
    if it["resolve_attempts"] >= max_attempts:
        it["link_pending"] = True                  # flag for a person; do NOT invent a zero
        return {"status": "not_found_ask_person", "attempts": it["resolve_attempts"]}
    return {"status": "retry", "attempts": it["resolve_attempts"]}


# ── ingestion + rollups (repeatable; split by audience, never blended) ────────
def ingest_snapshot(ledger, *, content_item_id, captured_at, metric, value, platform=None) -> str:
    """Idempotent: the same snapshot re-ingested overwrites, so a nightly re-run is a no-op."""
    return ledger.upsert_snapshot(content_item_id=content_item_id, captured_at=captured_at,
                                  metric=metric, value=value, platform=platform)


def recompute_rollups(ledger, *, period) -> dict:
    """Aggregate snapshots into rollups keyed by (audience, metric). Audiences are NEVER blended:
    a snapshot with an unknown audience is left out of the audience rollups, not averaged in.
    Idempotent — re-running overwrites the same rows."""
    totals: dict[tuple, float] = {}
    for s in ledger.performance_snapshot:
        it = ledger.content_item.get(s["content_item_id"])
        audience = it.get("audience") if it else None
        if audience not in ("trade", "public"):
            continue                                # never fold an unknown audience into a number
        totals[(audience, s["metric"])] = totals.get((audience, s["metric"]), 0) + s["value"]
    for (audience, metric), value in totals.items():
        ledger.upsert_rollup(period=period, audience=audience, metric=metric, value=value)
    return totals


def rollups_by_audience(ledger, *, period) -> dict:
    """{'trade': {metric: value}, 'public': {metric: value}} — split, never a single blended number."""
    out: dict[str, dict] = {}
    for r in ledger.metric_rollup:
        if r["period"] == period:
            out.setdefault(r["audience"], {})[r["metric"]] = r["value"]
    return out


# ── the four HITL failure counters (kept separate; an average hides all four) ─
def hitl_counters(ledger) -> dict:
    """Nobody opened it · opened and undecided · approved and never posted · approved and never applied."""
    c = {"nobody_opened": 0, "opened_undecided": 0, "approved_never_posted": 0, "approved_never_applied": 0}
    for it in ledger.content_item.values():
        state, opened = it.get("state"), it.get("opened_at")
        if state == "expired":
            c["nobody_opened" if not opened else "opened_undecided"] += 1
        if state == "approved" and not it.get("posted_url") and not it.get("scheduled_for"):
            c["approved_never_posted"] += 1
    for p in getattr(ledger, "proposal", []):
        if p.get("status") == "approved" and not p.get("applied_at"):
            c["approved_never_applied"] += 1
    return c


# ── scoreboard: distance from target, change on last period ──────────────────
def scoreboard(ledger, *, period, previous_period=None) -> list[dict]:
    """Per (audience, metric): the value, distance from target, and change on last period. Never
    blends audiences — every row names its audience."""
    targets = {(t["audience"], t["metric"]): t["value"]
               for t in getattr(ledger, "target", []) if t.get("metric")}
    prev = {(r["audience"], r["metric"]): r["value"]
            for r in ledger.metric_rollup if previous_period and r["period"] == previous_period}
    rows = []
    for r in ledger.metric_rollup:
        if r["period"] != period:
            continue
        key = (r["audience"], r["metric"])
        tgt = targets.get(key)
        rows.append({"audience": r["audience"], "metric": r["metric"], "value": r["value"],
                     "target": tgt, "distance_from_target": (r["value"] - tgt) if tgt is not None else None,
                     "change_on_last": (r["value"] - prev[key]) if key in prev else None})
    return rows
