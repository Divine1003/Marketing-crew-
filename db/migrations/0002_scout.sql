-- db/migrations/0002_scout.sql — Stream D. The table §7 deferred to Scout.
-- Forward-only, idempotent. Adds scan_item: what Scout gated, with the three-state gate + reason.

BEGIN;

CREATE TABLE IF NOT EXISTS scan_item (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  source          text NOT NULL,                        -- the bucket/source it came from
  source_url      text,
  raw             text NOT NULL,
  classified_as   text,
  relevance       real,
  risk            real,
  half_life_hours real,
  no_go_hit       text,                                 -- the specific rule id, if any
  gate_state      gate_state NOT NULL DEFAULT 'block',  -- fail closed: unset == blocked
  drop_reason     drop_reason,
  created_at      timestamptz NOT NULL DEFAULT now(),
  -- if it never reached a person (blocked), the row must say why
  CONSTRAINT scan_item_block_has_reason CHECK (gate_state <> 'block' OR drop_reason IS NOT NULL)
);

CREATE INDEX IF NOT EXISTS idx_scan_item_gate ON scan_item(gate_state);

-- content_item gains a link back to the scan row that surfaced it (Scout sets it).
ALTER TABLE content_item ADD COLUMN IF NOT EXISTS origin_scan_id uuid REFERENCES scan_item(id);

-- Scout writes scan_item (ledger, not canon).
GRANT SELECT, INSERT, UPDATE ON scan_item TO crew_agent;

COMMIT;
