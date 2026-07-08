-- ============================================================================
-- db/schema.sql — GENERATED SNAPSHOT of db/migrations/0001_init.sql
-- Do NOT hand-edit. Regenerate with:  cp db/migrations/0001_init.sql db/schema.sql
-- (kept for reference/diffing; the migration is canonical)
-- ============================================================================

-- ============================================================================
-- 0001_init.sql — Plural Marketing Crew ledger (Stream A)
-- PostgreSQL 16 + pgvector. Single-brand (Plural Health) with a brand_id seam
-- so multi-brand is an INSERT, not a migration.
--
-- This migration is the CANONICAL schema. db/schema.sql is a generated snapshot
-- of this file for reference/diffing; do not hand-edit the snapshot.
--
-- One spine (content_item) serves all three consumers:
--   • memory     — embedding columns for semantic recall over past work
--   • dashboard  — status + content_event + performance_snapshot
--   • optimizer  — target / metric_rollup + kill/edit signals
--
-- Embedding dim assumes a 1024-d embedder. Change vector(1024) to match yours
-- (keep it in sync with EMBEDDINGS_DIM in .env / crew/embeddings.py).
--
-- DELTAS from the originally-drafted schema (flagged during the build pass,
-- pending live-DB verification — see tools/run-states/stream-a.md):
--   [FIX-1] content_item.awaiting_review_at added so approval_seconds references
--           a real column (content_event remains the authoritative timeline).
--   [FIX-2] target gets a partial UNIQUE index so two active targets can't
--           collide on (brand, platform, metric, window).
--   [FIX-3] content_item CHECK: non-event kinds must carry a platform.
--   [FIX-4] target."window" -> target.window_kind. WINDOW is a reserved word in
--           PostgreSQL; a bare column named `window` is a syntax risk. Renamed
--           rather than quoted so downstream queries never need to quote it.
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;   -- gen_random_uuid()

-- ── Enums ───────────────────────────────────────────────────────────────────
-- Wrapped in DO blocks so the migration is re-runnable without erroring on
-- already-existing types (CREATE TYPE has no IF NOT EXISTS).
DO $$ BEGIN
  CREATE TYPE platform AS ENUM ('linkedin','x','instagram','facebook');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE item_kind AS ENUM ('scheduled_post','trend_post','reply','event');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE lane AS ENUM ('weekly_batch','fast_lane','digest');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE item_status AS ENUM
    ('drafted','awaiting_review','approved','scheduled','posted','killed','expired');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE source_kind AS ENUM ('research','trend','reply_candidate','event','manual');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE link_placement AS ENUM ('body','first_comment','bio','none');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE verdict AS ENUM ('approve','edit','kill');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE actor_kind AS ENUM ('agent','human','system');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE canon_type AS ENUM ('voice','no_go','approved_claim','locked_decision');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE media_type AS ENUM ('image','video');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE event_action AS ENUM ('speak','attend','exhibit');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE metric_kind AS ENUM ('reach','impressions','engagement_rate','follower_growth',
                                   'inbound_dms','link_clicks','conversions',
                                   'unfollow_rate','negative_sentiment');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE target_window AS ENUM ('weekly','monthly');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- ── Brand (the seam) ────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS brand (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  slug        text UNIQUE NOT NULL,
  name        text NOT NULL,
  timezone    text NOT NULL DEFAULT 'Africa/Lagos',
  created_at  timestamptz NOT NULL DEFAULT now()
);

-- ── Brand canon: voice, no-go list, approved claims, locked decisions ────────
-- Always-loaded / retrieved. Human-owned, version-controlled.
CREATE TABLE IF NOT EXISTS brand_canon (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  brand_id    uuid NOT NULL REFERENCES brand(id),
  doc_type    canon_type NOT NULL,
  slug        text NOT NULL,                  -- stable key within (brand, doc_type), e.g. 'no_go.medical_advice'
  body        text NOT NULL,
  embedding   vector(1024),
  version     int  NOT NULL DEFAULT 1,
  active      boolean NOT NULL DEFAULT true,
  created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS brand_canon_lookup ON brand_canon (brand_id, doc_type) WHERE active;
-- One active row per logical canon doc; re-seeding bumps version + deactivates the old row.
CREATE UNIQUE INDEX IF NOT EXISTS brand_canon_active_uniq
  ON brand_canon (brand_id, doc_type, slug) WHERE active;

-- ── Raw scan log (green tier; high volume, pre-scoring) ─────────────────────
-- Everything scanned lands here; only surfaced rows become content_item.
CREATE TABLE IF NOT EXISTS scan_item (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  brand_id      uuid NOT NULL REFERENCES brand(id),
  source        text NOT NULL,            -- 'x' | 'linkedin' | 'news:<domain>' | 'events:<site>'
  source_url    text,
  raw           jsonb NOT NULL,
  classified_as source_kind,
  relevance     numeric(4,3),
  risk          numeric(4,3),
  no_go_hit     text,                      -- which no-go rule killed it, if any
  surfaced      boolean NOT NULL DEFAULT false,
  scanned_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS scan_item_recent ON scan_item (brand_id, scanned_at DESC);
CREATE INDEX IF NOT EXISTS scan_item_triage ON scan_item (brand_id, surfaced, classified_as);

-- ── Content item: the ledger spine ──────────────────────────────────────────
CREATE TABLE IF NOT EXISTS content_item (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  brand_id         uuid NOT NULL REFERENCES brand(id),
  kind             item_kind NOT NULL,
  platform         platform,                       -- null only for events (enforced below)
  lane             lane NOT NULL,
  status           item_status NOT NULL DEFAULT 'drafted',
  source           source_kind NOT NULL,
  origin_scan_id   uuid REFERENCES scan_item(id),

  title            text,
  body             text,                           -- caption / reply text
  link_url         text,
  link_place       link_placement NOT NULL DEFAULT 'none',
  target_post_url  text,                           -- replies: the original post

  relevance        numeric(4,3),
  risk             numeric(4,3),
  half_life_hours  numeric(6,2),                   -- freshness decay for fast lane

  scheduled_for    timestamptz,
  posted_at        timestamptz,
  external_post_id text,                           -- platform id once live -> analytics match

  reviewed_by      text,
  awaiting_review_at timestamptz,                  -- [FIX-1] set on -> awaiting_review
  reviewed_at      timestamptz,
  verdict          verdict,
  was_edited       boolean NOT NULL DEFAULT false,
  kill_reason      text,
  approval_seconds int,                            -- reviewed_at - awaiting_review_at (HITL health)

  embedding        vector(1024),                   -- semantic recall over past content
  created_at       timestamptz NOT NULL DEFAULT now(),
  updated_at       timestamptz NOT NULL DEFAULT now(),

  -- [FIX-3] non-event kinds must name a platform; events may omit it.
  CONSTRAINT content_item_platform_ck
    CHECK (kind = 'event' OR platform IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS content_status   ON content_item (brand_id, status);
CREATE INDEX IF NOT EXISTS content_schedule ON content_item (brand_id, platform, scheduled_for);
CREATE INDEX IF NOT EXISTS content_lane     ON content_item (brand_id, lane, status);
CREATE INDEX IF NOT EXISTS content_embed    ON content_item USING hnsw (embedding vector_cosine_ops);

-- ── Media assets (pre-sized per platform) ───────────────────────────────────
CREATE TABLE IF NOT EXISTS content_media (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  content_item_id  uuid NOT NULL REFERENCES content_item(id) ON DELETE CASCADE,
  type             media_type NOT NULL,
  uri              text NOT NULL,                  -- drive / object-store path
  platform_spec    text,                           -- e.g. 'ig_portrait_1080x1350'
  generated        boolean NOT NULL DEFAULT false,
  created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS content_media_item ON content_media (content_item_id);

-- ── Event detail (kind = 'event') ───────────────────────────────────────────
CREATE TABLE IF NOT EXISTS event_detail (
  content_item_id  uuid PRIMARY KEY REFERENCES content_item(id) ON DELETE CASCADE,
  event_date       date,
  cfp_deadline     date,
  reg_deadline     date,
  location         text,
  action_type      event_action,
  est_cost_ngn     numeric(14,2)
);
CREATE INDEX IF NOT EXISTS event_deadline ON event_detail (cfp_deadline);

-- ── Content event log: full state-transition audit ──────────────────────────
-- Powers the activity stream and EXACT latency / kill / edit metrics.
CREATE TABLE IF NOT EXISTS content_event (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  content_item_id  uuid NOT NULL REFERENCES content_item(id) ON DELETE CASCADE,
  event_type       text NOT NULL,   -- drafted|awaiting_review|approved|scheduled|posted|killed|edited|expired
  actor            actor_kind NOT NULL,
  actor_id         text,
  meta             jsonb,
  at               timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS content_event_item ON content_event (content_item_id, at);
CREATE INDEX IF NOT EXISTS content_event_type ON content_event (event_type, at DESC);

-- ── Performance snapshots (nightly analytics pull; one row per fetch) ────────
CREATE TABLE IF NOT EXISTS performance_snapshot (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  content_item_id  uuid NOT NULL REFERENCES content_item(id) ON DELETE CASCADE,
  fetched_at       timestamptz NOT NULL DEFAULT now(),
  reach            int,
  impressions      int,
  likes            int,
  comments         int,
  shares           int,
  saves            int,
  link_clicks      int,
  raw              jsonb
);
CREATE INDEX IF NOT EXISTS perf_item ON performance_snapshot (content_item_id, fetched_at DESC);

-- ── Targets (KPI config; version-controlled, human-owned, agent-readonly) ───
CREATE TABLE IF NOT EXISTS target (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  brand_id         uuid NOT NULL REFERENCES brand(id),
  platform         platform,                       -- null = group-level
  metric           metric_kind NOT NULL,
  target_value     numeric(14,3) NOT NULL,
  window_kind      target_window NOT NULL,         -- [FIX-4] renamed from reserved word `window`
  priority_weight  numeric(4,2) NOT NULL DEFAULT 1.0,
  is_guardrail     boolean NOT NULL DEFAULT false, -- e.g. unfollow_rate, negative_sentiment
  version          int NOT NULL DEFAULT 1,
  effective_from   date NOT NULL DEFAULT current_date,
  active           boolean NOT NULL DEFAULT true
);
CREATE INDEX IF NOT EXISTS target_active ON target (brand_id, metric) WHERE active;
-- [FIX-2] at most one active target per (brand, platform-or-group, metric, window).
CREATE UNIQUE INDEX IF NOT EXISTS target_active_uniq
  ON target (brand_id, COALESCE(platform::text,'group'), metric, window_kind) WHERE active;

-- ── Metric rollups (periodic actuals; dashboard + optimizer read these) ─────
CREATE TABLE IF NOT EXISTS metric_rollup (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  brand_id      uuid NOT NULL REFERENCES brand(id),
  platform      platform,
  metric        metric_kind NOT NULL,
  period_start  date NOT NULL,
  period_end    date NOT NULL,
  actual_value  numeric(14,3) NOT NULL,
  computed_at   timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS metric_rollup_uniq
  ON metric_rollup (brand_id, COALESCE(platform::text,'group'), metric, period_start, period_end);

-- ── Learned / episodic memory (optional; Mem0 may own this, table is the seam) ─
CREATE TABLE IF NOT EXISTS learned_memory (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  brand_id      uuid NOT NULL REFERENCES brand(id),
  statement     text NOT NULL,                     -- "carousels outperform single images for us on LinkedIn"
  evidence      jsonb,                             -- refs to content_item ids / metrics
  confidence    numeric(4,3),
  embedding     vector(1024),
  active        boolean NOT NULL DEFAULT true,
  created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS learned_embed  ON learned_memory USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS learned_active ON learned_memory (brand_id) WHERE active;

-- ── updated_at trigger ──────────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION touch_updated_at() RETURNS trigger AS $$
BEGIN NEW.updated_at = now(); RETURN NEW; END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS content_item_touch ON content_item;
CREATE TRIGGER content_item_touch
  BEFORE UPDATE ON content_item
  FOR EACH ROW EXECUTE FUNCTION touch_updated_at();

-- ── Seed the single brand ───────────────────────────────────────────────────
INSERT INTO brand (slug, name) VALUES ('plural-health','Plural Health')
  ON CONFLICT (slug) DO NOTHING;

-- ── Notes ───────────────────────────────────────────────────────────────────
-- • Daily reply cap and per-platform posting caps are enforced in app logic,
--   not the schema (query content_item by lane/platform/posted_at for the day).
-- • approval_seconds is denormalized for fast HITL dashboards; the authoritative
--   timeline always lives in content_event.
-- • For multi-brand later: add brand rows, scope every query by brand_id, and
--   add a brand switcher in the console. No schema change required.
