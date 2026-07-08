"""crew/ledger.py — typed read/write helpers over the content ledger.

The ledger is the one source of truth: memory the agents retrieve from, data the
dashboard queries, signal the optimizer learns from. Every state change to a
content_item also writes a content_event row, so the audit log is authoritative
for HITL metrics (latency, kill rate, edit rate) — the denormalized
approval_seconds is just a fast read.

The connection is injected (psycopg connection) so this module has no global DB
state and is unit-testable with a fake cursor. Use Ledger.connect() for real use.
"""
from __future__ import annotations

from typing import Any, Optional

import embeddings  # crew/embeddings.py (same dir)

VERDICT_TO_STATUS = {"approve": "approved", "edit": "approved", "kill": "killed"}
VERDICT_TO_EVENT = {"approve": "approved", "edit": "edited", "kill": "killed"}


class Ledger:
    def __init__(self, conn):
        self.conn = conn

    @classmethod
    def connect(cls) -> "Ledger":
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "db"))
        from conn import connect  # noqa: PLC0415
        return cls(connect())

    # ── internal ────────────────────────────────────────────────────────────
    def _one(self, sql: str, params: tuple = ()) -> Optional[tuple]:
        with self.conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()

    def _all(self, sql: str, params: tuple = ()) -> list[tuple]:
        with self.conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()

    def _exec(self, sql: str, params: tuple = ()) -> None:
        with self.conn.cursor() as cur:
            cur.execute(sql, params)

    def log_event(self, item_id: str, event_type: str, actor: str,
                  actor_id: str | None = None, meta: dict | None = None) -> None:
        import json
        self._exec(
            "INSERT INTO content_event (content_item_id, event_type, actor, actor_id, meta) "
            "VALUES (%s, %s, %s, %s, %s::jsonb)",
            (item_id, event_type, actor, actor_id, json.dumps(meta) if meta else None),
        )

    # ── brand / canon / targets (reads) ──────────────────────────────────────
    def brand_id(self, slug: str = "plural-health") -> str:
        row = self._one("SELECT id FROM brand WHERE slug = %s", (slug,))
        if not row:
            raise LookupError(f"no brand with slug {slug!r}; run db/seed.py")
        return row[0]

    def active_canon(self, brand_id: str, doc_type: str) -> list[tuple[str, str]]:
        """[(slug, body)] for an always-loaded canon type (voice, no_go, ...)."""
        return self._all(
            "SELECT slug, body FROM brand_canon "
            "WHERE brand_id = %s AND doc_type = %s AND active ORDER BY slug",
            (brand_id, doc_type),
        )

    def no_go_rules(self, brand_id: str) -> list[tuple[str, str]]:
        return self.active_canon(brand_id, "no_go")

    def canon_text(self, brand_id: str, doc_type: str) -> str:
        """Concatenated bodies for direct system-prompt injection."""
        return "\n\n".join(body for _, body in self.active_canon(brand_id, doc_type))

    def search_canon(self, brand_id: str, query: str, k: int = 5) -> list[tuple[str, str, float]]:
        """Semantic recall over canon. Returns [(slug, body, similarity)]."""
        vec = embeddings.get_embedder().embed([query])[0]
        lit = embeddings.to_pgvector(vec)
        return self._all(
            "SELECT slug, body, 1 - (embedding <=> %s::vector) AS sim "
            "FROM brand_canon WHERE brand_id = %s AND active AND embedding IS NOT NULL "
            "ORDER BY embedding <=> %s::vector LIMIT %s",
            (lit, brand_id, lit, k),
        )

    def targets(self, brand_id: str) -> list[dict]:
        rows = self._all(
            "SELECT platform, metric, target_value, window_kind, priority_weight, is_guardrail "
            "FROM target WHERE brand_id = %s AND active "
            "ORDER BY is_guardrail, COALESCE(platform::text,'group'), metric",
            (brand_id,),
        )
        return [dict(platform=p, metric=m, target_value=float(v), window=w,
                     priority_weight=float(pw), guardrail=g)
                for (p, m, v, w, pw, g) in rows]

    # ── content_item lifecycle (writes; each one audits via content_event) ────
    def create_item(self, brand_id: str, *, kind: str, lane: str, source: str,
                    platform: str | None = None, body: str | None = None,
                    title: str | None = None, link_url: str | None = None,
                    link_place: str = "none", target_post_url: str | None = None,
                    relevance: float | None = None, risk: float | None = None,
                    half_life_hours: float | None = None,
                    origin_scan_id: str | None = None,
                    embedding: list[float] | None = None,
                    actor: str = "agent", actor_id: str | None = None) -> str:
        vec_lit = embeddings.to_pgvector(embedding) if embedding else None
        row = self._one(
            "INSERT INTO content_item "
            "(brand_id, kind, platform, lane, status, source, origin_scan_id, title, body, "
            " link_url, link_place, target_post_url, relevance, risk, half_life_hours, embedding) "
            "VALUES (%s,%s,%s,%s,'drafted',%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::vector) RETURNING id",
            (brand_id, kind, platform, lane, source, origin_scan_id, title, body,
             link_url, link_place, target_post_url, relevance, risk, half_life_hours, vec_lit),
        )
        item_id = row[0]
        self.log_event(item_id, "drafted", actor, actor_id)
        return item_id

    def set_draft(self, item_id: str, *, body: str, link_url: str | None = None,
                  link_place: str = "none", title: str | None = None,
                  actor: str = "agent", actor_id: str | None = None) -> None:
        """Write the pipeline's drafted caption/link onto an item (stays 'drafted')."""
        self._exec(
            "UPDATE content_item SET body=%s, link_url=%s, link_place=%s, "
            "title=COALESCE(%s, title) WHERE id=%s",
            (body, link_url, link_place, title, item_id),
        )
        self.log_event(item_id, "drafted", actor, actor_id, {"stage": "caption"})

    def submit_for_review(self, item_id: str, actor: str = "agent") -> None:
        self._exec(
            "UPDATE content_item SET status='awaiting_review', awaiting_review_at=now() WHERE id=%s",
            (item_id,),
        )
        self.log_event(item_id, "awaiting_review", actor)

    def review(self, item_id: str, verdict: str, reviewed_by: str,
               edited: bool = False, kill_reason: str | None = None) -> None:
        """Human verdict. Sets reviewed_at + approval_seconds (from awaiting_review_at)."""
        if verdict not in VERDICT_TO_STATUS:
            raise ValueError(f"verdict must be approve|edit|kill, got {verdict!r}")
        status = VERDICT_TO_STATUS[verdict]
        was_edited = edited or verdict == "edit"
        self._exec(
            "UPDATE content_item SET status=%s, verdict=%s, reviewed_by=%s, reviewed_at=now(), "
            "was_edited=%s, kill_reason=%s, "
            "approval_seconds = EXTRACT(EPOCH FROM (now() - awaiting_review_at))::int "
            "WHERE id=%s",
            (status, verdict, reviewed_by, was_edited, kill_reason, item_id),
        )
        self.log_event(item_id, VERDICT_TO_EVENT[verdict], "human", reviewed_by,
                       {"edited": was_edited, "kill_reason": kill_reason})

    def schedule(self, item_id: str, when, actor: str = "human", actor_id: str | None = None) -> None:
        self._exec(
            "UPDATE content_item SET status='scheduled', scheduled_for=%s WHERE id=%s",
            (when, item_id),
        )
        self.log_event(item_id, "scheduled", actor, actor_id, {"scheduled_for": str(when)})

    def mark_posted(self, item_id: str, external_post_id: str | None = None,
                    actor: str = "human", actor_id: str | None = None) -> None:
        self._exec(
            "UPDATE content_item SET status='posted', posted_at=now(), external_post_id=%s WHERE id=%s",
            (external_post_id, item_id),
        )
        self.log_event(item_id, "posted", actor, actor_id, {"external_post_id": external_post_id})

    def expire(self, item_id: str, actor: str = "system") -> None:
        self._exec("UPDATE content_item SET status='expired' WHERE id=%s", (item_id,))
        self.log_event(item_id, "expired", actor)

    def add_event_detail(self, item_id: str, *, event_date=None, cfp_deadline=None,
                         reg_deadline=None, location: str | None = None,
                         action_type: str | None = None, est_cost_ngn=None) -> None:
        """Persist an event candidate's detail (deadlines) for the Friday digest."""
        self._exec(
            "INSERT INTO event_detail "
            "(content_item_id, event_date, cfp_deadline, reg_deadline, location, action_type, est_cost_ngn) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT (content_item_id) DO UPDATE SET "
            "event_date=EXCLUDED.event_date, cfp_deadline=EXCLUDED.cfp_deadline, "
            "reg_deadline=EXCLUDED.reg_deadline, location=EXCLUDED.location, "
            "action_type=EXCLUDED.action_type, est_cost_ngn=EXCLUDED.est_cost_ngn",
            (item_id, event_date, cfp_deadline, reg_deadline, location, action_type, est_cost_ngn),
        )

    # ── reply cap (enforced in app logic, queried from the ledger) ────────────
    def replies_today(self, brand_id: str, tz: str = "Africa/Lagos") -> int:
        row = self._one(
            "SELECT count(*) FROM content_item "
            "WHERE brand_id=%s AND kind='reply' AND lane='fast_lane' "
            "AND posted_at IS NOT NULL "
            "AND (posted_at AT TIME ZONE %s)::date = (now() AT TIME ZONE %s)::date",
            (brand_id, tz, tz),
        )
        return int(row[0]) if row else 0

    def reply_cap_ok(self, brand_id: str, daily_cap: int) -> bool:
        return self.replies_today(brand_id) < daily_cap

    # ── scan / media / performance writers ────────────────────────────────────
    def log_scan(self, brand_id: str, *, source: str, raw: dict,
                 source_url: str | None = None, classified_as: str | None = None,
                 relevance: float | None = None, risk: float | None = None,
                 no_go_hit: str | None = None, surfaced: bool = False) -> str:
        import json
        row = self._one(
            "INSERT INTO scan_item "
            "(brand_id, source, source_url, raw, classified_as, relevance, risk, no_go_hit, surfaced) "
            "VALUES (%s,%s,%s,%s::jsonb,%s,%s,%s,%s,%s) RETURNING id",
            (brand_id, source, source_url, json.dumps(raw), classified_as,
             relevance, risk, no_go_hit, surfaced),
        )
        return row[0]

    def add_media(self, item_id: str, *, media_type: str, uri: str,
                  platform_spec: str | None = None, generated: bool = False) -> str:
        row = self._one(
            "INSERT INTO content_media (content_item_id, type, uri, platform_spec, generated) "
            "VALUES (%s,%s,%s,%s,%s) RETURNING id",
            (item_id, media_type, uri, platform_spec, generated),
        )
        return row[0]

    def add_snapshot(self, item_id: str, metrics: dict[str, Any]) -> str:
        import json
        cols = ("reach", "impressions", "likes", "comments", "shares", "saves", "link_clicks")
        vals = [metrics.get(c) for c in cols]
        row = self._one(
            "INSERT INTO performance_snapshot "
            "(content_item_id, reach, impressions, likes, comments, shares, saves, link_clicks, raw) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb) RETURNING id",
            (item_id, *vals, json.dumps(metrics)),
        )
        return row[0]

    # ── HITL health (read helpers; the dashboard/optimizer lean on these) ─────
    def hitl_health(self, brand_id: str, days: int = 7) -> dict:
        row = self._one(
            "SELECT "
            "  avg(approval_seconds)::int, "
            "  count(*) FILTER (WHERE verdict='kill'), "
            "  count(*) FILTER (WHERE was_edited), "
            "  count(*) FILTER (WHERE verdict IS NOT NULL) "
            "FROM content_item "
            "WHERE brand_id=%s AND reviewed_at > now() - (%s || ' days')::interval",
            (brand_id, days),
        )
        avg_s, kills, edits, reviewed = row or (None, 0, 0, 0)
        denom = reviewed or 1
        return {
            "avg_approval_seconds": avg_s,
            "kill_rate": round(kills / denom, 3),
            "edit_rate": round(edits / denom, 3),
            "reviewed": reviewed,
        }

    # ── Dashboard / analytics (Stream G) ──────────────────────────────────────
    def item_id_by_external(self, brand_id: str, external_post_id: str) -> str | None:
        row = self._one(
            "SELECT id FROM content_item WHERE brand_id=%s AND external_post_id=%s",
            (brand_id, external_post_id),
        )
        return row[0] if row else None

    def upsert_rollup(self, brand_id: str, platform: str | None, metric: str,
                      period_start: str, period_end: str, actual_value: float) -> None:
        """Idempotent: ON CONFLICT on the (brand, platform-or-group, metric, period)
        unique index → overwrite actual_value. Re-running ingestion is safe."""
        self._exec(
            "INSERT INTO metric_rollup "
            "(brand_id, platform, metric, period_start, period_end, actual_value) "
            "VALUES (%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT (brand_id, COALESCE(platform::text,'group'), metric, period_start, period_end) "
            "DO UPDATE SET actual_value=EXCLUDED.actual_value, computed_at=now()",
            (brand_id, platform, metric, period_start, period_end, actual_value),
        )

    def snapshots_in_period(self, brand_id: str, period_start: str, period_end: str) -> list[dict]:
        rows = self._all(
            "SELECT ps.content_item_id, ci.platform, ps.fetched_at, "
            "       ps.reach, ps.impressions, ps.likes, ps.comments, ps.shares, ps.saves, ps.link_clicks "
            "FROM performance_snapshot ps JOIN content_item ci ON ci.id = ps.content_item_id "
            "WHERE ci.brand_id=%s AND ps.fetched_at::date BETWEEN %s AND %s",
            (brand_id, period_start, period_end),
        )
        cols = ("content_item_id", "platform", "fetched_at", "reach", "impressions",
                "likes", "comments", "shares", "saves", "link_clicks")
        return [dict(zip(cols, r)) for r in rows]

    def recent_events(self, brand_id: str, limit: int = 20) -> list[dict]:
        rows = self._all(
            "SELECT ce.event_type, ce.actor, ce.actor_id, ce.at, ci.kind, ci.platform "
            "FROM content_event ce JOIN content_item ci ON ci.id = ce.content_item_id "
            "WHERE ci.brand_id=%s ORDER BY ce.at DESC LIMIT %s",
            (brand_id, limit),
        )
        cols = ("event_type", "actor", "actor_id", "at", "kind", "platform")
        return [dict(zip(cols, r)) for r in rows]

    def attention_items(self, brand_id: str) -> list[dict]:
        """Items awaiting review, oldest first — the SLA hero is row 0."""
        rows = self._all(
            "SELECT id, kind, platform, lane, awaiting_review_at, half_life_hours "
            "FROM content_item WHERE brand_id=%s AND status='awaiting_review' "
            "ORDER BY awaiting_review_at ASC NULLS LAST",
            (brand_id,),
        )
        cols = ("id", "kind", "platform", "lane", "awaiting_review_at", "half_life_hours")
        return [dict(zip(cols, r)) for r in rows]
