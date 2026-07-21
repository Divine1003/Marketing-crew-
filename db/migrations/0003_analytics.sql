-- db/migrations/0003_analytics.sql — Stream K. The measurement tables §7 deferred to analytics.
-- Forward-only, idempotent. performance_snapshot (per-post numbers) + metric_rollup (aggregates,
-- split by audience and never blended).

BEGIN;

CREATE TABLE IF NOT EXISTS performance_snapshot (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  content_item_id uuid NOT NULL REFERENCES content_item(id) ON DELETE CASCADE,
  captured_at     timestamptz NOT NULL,
  platform        platform,
  metric          text NOT NULL,
  value           numeric NOT NULL,
  -- ingestion is repeatable: the same snapshot re-ingested is an UPDATE, not a duplicate
  UNIQUE (content_item_id, captured_at, metric)
);

CREATE TABLE IF NOT EXISTS metric_rollup (
  id        uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  period    date NOT NULL,
  audience  audience NOT NULL,                 -- rollups are split by audience; never averaged across
  metric    text NOT NULL,
  value     numeric NOT NULL,
  -- one number per (period, audience, metric); re-running rollups overwrites, so it is idempotent
  UNIQUE (period, audience, metric)
);

CREATE INDEX IF NOT EXISTS idx_perf_snapshot_item ON performance_snapshot(content_item_id);
CREATE INDEX IF NOT EXISTS idx_metric_rollup_period ON metric_rollup(period, audience);

-- proposal.rollup_id can now reference a real rollup (was a bare uuid in 0001).
ALTER TABLE proposal
  ADD CONSTRAINT proposal_rollup_fk FOREIGN KEY (rollup_id) REFERENCES metric_rollup(id) NOT VALID;

GRANT SELECT, INSERT, UPDATE ON performance_snapshot, metric_rollup TO crew_agent;

COMMIT;
