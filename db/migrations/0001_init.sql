-- db/migrations/0001_init.sql — Stream A. The real ledger, built for the first time.
-- Postgres 16 + pgvector. Forward-only. IDEMPOTENT (guards on every object).
--
-- Matches implementation-plan.md §7 exactly for every enum, table and column it names. There is
-- NO pre-existing ledger to extend (the plan's "on top of the existing ledger" language does not
-- apply here — resolved in the Stream A dispatch), so content_item / content_media / target are
-- created in full. This supersedes the S0 schema (recoverable in git history).
--
-- Two deliberate, NON-SILENT departures from a literal reading of §7, both recorded in
-- tools/run-states/stream-a.md:
--   1. BASE-LEDGER columns/enums §7 does not name but a real content_item/media/target needs
--      (id, timestamps, kind, platform, copy, link placement). Every one is tagged  -- [base].
--   2. §7 OMITS tables later streams need (scan_item→D, content_event/audit, performance_snapshot
--      + metric_rollup→K, learned_memory). Per "match §7 exactly" they are NOT created here; they
--      are deferred to their own streams and listed in the run state. proposal.rollup_id is
--      therefore a bare uuid (no FK yet).
--
-- Fail-closed everywhere: may_mention / may_name default false, asset.rights defaults 'unknown'
-- (unreachable), an item is scheduled OR posted never both.

BEGIN;

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;      -- gen_random_uuid()

-- ── enums, exactly as §7 lists them ──────────────────────────────────────────
DO $$ BEGIN CREATE TYPE audience       AS ENUM ('trade','public'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE pillar         AS ENUM ('category_education','point_of_view','proof','product','company'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE gate_state     AS ENUM ('pass','flag','block'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE product_status AS ENUM ('designed','building','live','retired'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE customer_state AS ENUM ('prospect','current','former'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE claim_type     AS ENUM ('platform','world'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE approver_role  AS ENUM ('admin','first','second','viewer'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE review_scope   AS ENUM ('post','words','image'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE item_state     AS ENUM ('drafted','checked','illustrated','cleared','waiting','approved','awaiting_post','posted','measured','sent_back','killed','blocked','expired'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE lead_stage     AS ENUM ('new_dm','looks_like_lead','confirmed','sent_to_crm','not_a_lead'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- [base] enums content_item needs but §7 does not name (see run state):
DO $$ BEGIN CREATE TYPE platform       AS ENUM ('linkedin','x','instagram','facebook'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE item_kind      AS ENUM ('scheduled_post','trend_post','reply','event'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE link_placement AS ENUM ('body','first_comment','bio','none'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- =============================================================================
-- CANON  — human-owned. crew_agent gets SELECT only (grants at the foot of file).
-- =============================================================================

-- status and permission are different questions (may_mention is a separate switch from status).
CREATE TABLE IF NOT EXISTS product (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name             text NOT NULL,
  status           product_status NOT NULL,
  may_mention      boolean NOT NULL DEFAULT false,     -- fail closed: unmentionable until a human says otherwise
  hold_until       date,                               -- e.g. "in build, launching October"
  description_line text,                               -- the one line the crew must write within
  one_liner        text,
  updated_at       timestamptz NOT NULL DEFAULT now()
);

-- naming is a master gate; describing-without-naming is its own gate.
CREATE TABLE IF NOT EXISTS customer (
  id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  legal_name          text NOT NULL,
  display_name        text,
  state               customer_state NOT NULL DEFAULT 'prospect',
  since               date,
  until               date,
  may_name            boolean NOT NULL DEFAULT false,  -- fail closed
  may_describe_unnamed boolean NOT NULL DEFAULT false, -- "a teaching hospital in Abuja" still names them
  how_agreed          text,
  evidence_url        text,
  updated_at          timestamptz NOT NULL DEFAULT now()
);

-- per-scope grants: scope in name|logo|quote|numbers, each granted/revoked with a date.
CREATE TABLE IF NOT EXISTS customer_consent (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  customer_id  uuid NOT NULL REFERENCES customer(id),
  scope        text NOT NULL,                          -- name | logo | quote | numbers
  granted      boolean NOT NULL DEFAULT false,
  granted_at   timestamptz,
  revoked_at   timestamptz
);

CREATE TABLE IF NOT EXISTS customer_product (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  customer_id   uuid NOT NULL REFERENCES customer(id),
  product_id    uuid NOT NULL REFERENCES product(id),
  since         date,
  until         date,
  may_name_this boolean NOT NULL DEFAULT true,
  UNIQUE (customer_id, product_id)
);

-- is_approved_claim() is a lookup against this table. No embedding here, on purpose.
CREATE TABLE IF NOT EXISTS approved_claim (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  text          text NOT NULL,
  type          claim_type NOT NULL,
  product_id    uuid REFERENCES product(id),
  evidence_uri  text,
  evidence_note text,
  source_url    text,
  period_start  date,
  period_end    date,
  approved_by   text,
  approved_at   timestamptz,
  active        boolean NOT NULL DEFAULT false,        -- fail closed: seeded claims are proposals, not approvals
  superseded_by uuid REFERENCES approved_claim(id)
);

-- targets never blend audiences.
CREATE TABLE IF NOT EXISTS target (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  audience    audience NOT NULL,                       -- §7: target gains audience, not null
  metric      text NOT NULL,          -- [base]
  window_kind text NOT NULL,          -- [base] weekly|monthly (WINDOW is reserved)
  value       numeric NOT NULL,       -- [base]
  updated_at  timestamptz NOT NULL DEFAULT now()  -- [base]
);

CREATE TABLE IF NOT EXISTS campaign (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name         text NOT NULL,
  objective    text,
  owner_handle text,                                   -- every campaign has an owner and an end date
  starts_on    date,
  ends_on      date,
  active       boolean NOT NULL DEFAULT true
);

CREATE TABLE IF NOT EXISTS calendar_event (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name         text NOT NULL,
  date         date NOT NULL,
  kind         text,
  audience_hint audience,
  default_gate gate_state NOT NULL DEFAULT 'flag',     -- awareness days default to flag
  notes        text
);

CREATE TABLE IF NOT EXISTS approver (
  id      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  handle  text NOT NULL,
  email   text,
  role    approver_role NOT NULL,
  lanes   text[],
  active  boolean NOT NULL DEFAULT true
);

-- a proposal sits here until an admin approves it. Agents may INSERT; only admin resolves.
CREATE TABLE IF NOT EXISTS canon_proposal (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  target      text NOT NULL,                           -- which table/doc the change is for
  diff        text NOT NULL,
  proposed_by text,
  rationale   text,
  status      text NOT NULL DEFAULT 'pending',
  reviewed_by text,
  reviewed_at timestamptz
);

CREATE TABLE IF NOT EXISTS rota (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  weekend_of date NOT NULL,
  handle     text NOT NULL,
  role       approver_role NOT NULL
);

-- =============================================================================
-- LEDGER — agents read and write.
-- =============================================================================

-- asset: rights defaults 'unknown' (unreachable). folder_class maps to rights on Drive sync.
CREATE TABLE IF NOT EXISTS asset (
  id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  drive_file_id  text,
  uri            text,
  type           text,                                 -- image | video | ...
  folder_class   text,                                 -- cleared | needs_release | raw (from the Drive folder)
  rights         text NOT NULL DEFAULT 'unknown',      -- cleared | needs_release | raw | generated | unknown
  people_visible boolean NOT NULL DEFAULT false,
  release_on_file boolean NOT NULL DEFAULT false,
  expiry         date,
  tags           jsonb,
  indexed_at     timestamptz
);

CREATE TABLE IF NOT EXISTS research_brief (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  week_start date NOT NULL,
  body       text,
  embedding  vector(1024)
);

CREATE TABLE IF NOT EXISTS suggestion (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  brief_id   uuid REFERENCES research_brief(id),
  observation text,
  so_what    text,
  pillar     pillar,
  audience   audience,
  why_now    text,
  source_url text,
  conviction text,
  gap_note   text,
  status     text NOT NULL DEFAULT 'proposed'
);

-- the spine. §7 lists the columns content_item "gains"; the [base] ones make it a real table.
CREATE TABLE IF NOT EXISTS content_item (
  id                       uuid PRIMARY KEY DEFAULT gen_random_uuid(),   -- [base]
  kind                     item_kind,               -- [base]
  platform                 platform,                -- [base]
  copy                     text,                    -- [base] the finished words
  hashtags                 text,                    -- [base]
  link_placement           link_placement NOT NULL DEFAULT 'none',       -- [base]
  created_at               timestamptz NOT NULL DEFAULT now(),           -- [base]
  updated_at               timestamptz NOT NULL DEFAULT now(),           -- [base]
  -- §7 content_item gains:
  audience                 audience,
  pillar                   pillar,
  suggestion_id            uuid REFERENCES suggestion(id),
  product_id               uuid REFERENCES product(id),
  customer_id              uuid REFERENCES customer(id),
  campaign_id              uuid REFERENCES campaign(id),
  why_now                  text,
  expires_at               timestamptz,
  evergreen                boolean NOT NULL DEFAULT false,
  gate_state               gate_state,
  risk_note                text,
  risk_class               text,
  approver_handle          text,
  second_approver_handle   text,
  second_approver_required boolean NOT NULL DEFAULT false,
  opened_at                timestamptz,
  state                    item_state NOT NULL DEFAULT 'drafted',
  scheduled_for            timestamptz,
  posted_url               text,
  external_post_id         text,
  posted_at                timestamptz,
  link_pending             boolean NOT NULL DEFAULT false,
  resolve_attempts         integer NOT NULL DEFAULT 0,
  revision_count           integer NOT NULL DEFAULT 0,
  -- an item is scheduled OR posted, never both
  CONSTRAINT content_item_schedule_xor_post
    CHECK (NOT (scheduled_for IS NOT NULL AND posted_url IS NOT NULL))
);

-- one row per carousel slide (addressable so slide 3 regenerates alone). §7: gains alt_text, slide_index.
CREATE TABLE IF NOT EXISTS content_media (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),   -- [base]
  content_item_id uuid NOT NULL REFERENCES content_item(id) ON DELETE CASCADE,  -- [base]
  asset_id        uuid REFERENCES asset(id),                    -- [base]
  slide_index     integer NOT NULL DEFAULT 0,
  alt_text        text,
  UNIQUE (content_item_id, slide_index)
);

-- feedback is scoped, or it teaches nothing.
CREATE TABLE IF NOT EXISTS review_feedback (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  content_item_id uuid NOT NULL REFERENCES content_item(id) ON DELETE CASCADE,
  scope           review_scope NOT NULL,
  slide_index     integer,
  verdict         text,
  reason          text,
  note            text,
  drive_ref       text,
  actor_handle    text,
  at              timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS lead (
  id                     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  platform               text,
  handle                 text,
  first_message_at       timestamptz,
  source_content_item_id uuid REFERENCES content_item(id),
  stage                  lead_stage NOT NULL DEFAULT 'new_dm',
  conversation           jsonb,
  confirmed_by           text,
  confirmed_at           timestamptz,
  crm_ref                text,
  deleted_at             timestamptz            -- a deletion request is a query, not an excavation
);

CREATE TABLE IF NOT EXISTS proposal (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  week_start  date NOT NULL,
  hypothesis  text,
  metric      text,
  audience    audience,
  target_id   uuid REFERENCES target(id),
  rollup_id   uuid,                          -- no metric_rollup table yet (deferred to Stream K)
  status      text NOT NULL DEFAULT 'proposed',
  approved_by text,
  approved_at timestamptz,
  applied_at  timestamptz,
  result_note text
);

-- ── indexes ──────────────────────────────────────────────────────────────────
CREATE INDEX IF NOT EXISTS idx_content_item_state    ON content_item(state);
CREATE INDEX IF NOT EXISTS idx_content_item_audience ON content_item(audience);
CREATE INDEX IF NOT EXISTS idx_content_media_item    ON content_media(content_item_id);
CREATE INDEX IF NOT EXISTS idx_review_feedback_item  ON review_feedback(content_item_id);
CREATE INDEX IF NOT EXISTS idx_customer_consent_cust ON customer_consent(customer_id);
CREATE INDEX IF NOT EXISTS idx_customer_product_cust ON customer_product(customer_id);
CREATE INDEX IF NOT EXISTS idx_approved_claim_active ON approved_claim(active);
CREATE INDEX IF NOT EXISTS idx_asset_folder_class    ON asset(folder_class);
CREATE INDEX IF NOT EXISTS idx_suggestion_brief      ON suggestion(brief_id);
CREATE INDEX IF NOT EXISTS idx_lead_stage            ON lead(stage);
CREATE INDEX IF NOT EXISTS idx_research_brief_embed  ON research_brief USING hnsw (embedding vector_cosine_ops);

-- =============================================================================
-- ROLES — "agents propose, only an admin writes canon" becomes a permission.
-- =============================================================================
DO $$ BEGIN CREATE ROLE crew_admin; EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE ROLE crew_agent; EXCEPTION WHEN duplicate_object THEN NULL; END $$;

GRANT ALL ON ALL TABLES    IN SCHEMA public TO crew_admin;
GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO crew_admin;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO crew_admin;

-- canon: read only.
GRANT SELECT ON
  product, customer, customer_consent, customer_product, approved_claim,
  target, campaign, calendar_event, approver, rota
TO crew_agent;

-- ledger: read/write. Agents also INSERT proposals (they propose, they don't resolve).
GRANT SELECT, INSERT, UPDATE ON
  content_item, content_media, review_feedback, suggestion, research_brief,
  asset, lead, proposal, canon_proposal
TO crew_agent;

-- belt and braces: no write on any canon table, even if a blanket grant is added later.
REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON
  product, customer, customer_consent, customer_product, approved_claim,
  target, campaign, calendar_event, approver, rota
FROM crew_agent;

COMMIT;
