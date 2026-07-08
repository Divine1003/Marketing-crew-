"""dashboard/ingest.py — nightly analytics pull.

Reads either a native analytics export (CSV the human downloads — the Floor-1
default) or a read-only analytics API (per Track-0), normalizes it, and writes
per-post rows to performance_snapshot. The rollup step is a pure recompute from
the latest snapshot per item, then upserted into metric_rollup keyed by
(brand, platform, metric, period) — so re-running the whole pull is idempotent.

Account-level metrics (follower_growth, inbound_dms, conversions, unfollow_rate,
negative_sentiment) aren't in per-post analytics; they come from the account
export and are upserted straight into metric_rollup.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

import metrics as M

_POST_COLS = ("reach", "impressions", "likes", "comments", "shares", "saves", "link_clicks")


@dataclass
class PostRecord:
    external_post_id: str
    platform: str
    metrics: dict = field(default_factory=dict)
    fetched_for: str | None = None


class CSVExportSource:
    """Native per-post analytics export — the CONFIRMED v1 ingestion method
    (§8.3: native export, no analytics API in v1). Expects an external_post_id
    column plus any of the metric columns; unknown columns are ignored."""

    def __init__(self, path: str | Path, id_col: str = "external_post_id",
                 platform_col: str = "platform"):
        self.path, self.id_col, self.platform_col = Path(path), id_col, platform_col

    def fetch(self) -> list[PostRecord]:
        out = []
        with self.path.open(newline="") as f:
            for r in csv.DictReader(f):
                mets = {c: _int(r.get(c)) for c in _POST_COLS if r.get(c) not in (None, "")}
                out.append(PostRecord(
                    external_post_id=r[self.id_col], platform=r.get(self.platform_col, ""),
                    metrics=mets, fetched_for=r.get("date"),
                ))
        return out


class ApiSource:  # pragma: no cover - network
    def __init__(self, provider: str):
        self.provider = provider

    def fetch(self) -> list[PostRecord]:
        raise NotImplementedError(
            f"Read-only analytics API {self.provider!r} not wired; use CSVExportSource "
            "(native export) until Track-0 provisions API access.")


def ingest_post_snapshots(ledger, brand_id: str, source) -> dict:
    """Resolve each export row to a content_item via external_post_id and write a
    performance_snapshot. Returns {ingested, unmatched}."""
    ingested = unmatched = 0
    for rec in source.fetch():
        item_id = ledger.item_id_by_external(brand_id, rec.external_post_id)
        if not item_id:
            unmatched += 1
            continue
        ledger.add_snapshot(item_id, {**rec.metrics, "platform": rec.platform,
                                      "fetched_for": rec.fetched_for})
        ingested += 1
    return {"ingested": ingested, "unmatched": unmatched}


def recompute_rollups(ledger, brand_id: str, period_start: str, period_end: str) -> int:
    """Recompute post-derived metric_rollup rows from snapshots in the period and
    upsert them. Idempotent: pure function of the latest snapshot per item."""
    snaps = ledger.snapshots_in_period(brand_id, period_start, period_end)
    rows = M.rollup_post_metrics(snaps, period_start, period_end)
    for r in rows:
        ledger.upsert_rollup(brand_id, r.platform, r.metric, r.period_start, r.period_end, r.actual_value)
    return len(rows)


def ingest_account_rollups(ledger, brand_id: str, records: list[dict],
                           period_start: str, period_end: str) -> int:
    """records: [{platform?, metric, actual_value}] from the account export."""
    n = 0
    for rec in records:
        plat = rec.get("platform")
        plat = None if plat in (None, "group") else plat
        ledger.upsert_rollup(brand_id, plat, rec["metric"], period_start, period_end,
                             float(rec["actual_value"]))
        n += 1
    return n


def _int(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None
