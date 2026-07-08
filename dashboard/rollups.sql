-- dashboard/rollups.sql — server-side metric rollups + dashboard read views.
--
-- The Python in metrics.py mirrors this logic for offline tests; this is the
-- authoritative live computation. The post-derived recompute is idempotent: it
-- aggregates the LATEST snapshot per item for the period and upserts on the
-- metric_rollup unique index, so re-running a nightly pull yields identical rows.
--
-- Params: :brand (uuid), :p_start (date), :p_end (date).

-- ── Post-derived rollups: reach / impressions / link_clicks / engagement_rate ─
WITH latest AS (
  SELECT DISTINCT ON (ps.content_item_id)
         ps.content_item_id, ci.platform,
         ps.reach, ps.impressions, ps.likes, ps.comments, ps.shares, ps.saves, ps.link_clicks
  FROM performance_snapshot ps
  JOIN content_item ci ON ci.id = ps.content_item_id
  WHERE ci.brand_id = :brand
    AND ps.fetched_at::date BETWEEN :p_start AND :p_end
  ORDER BY ps.content_item_id, ps.fetched_at DESC
),
agg AS (
  SELECT platform,
         sum(coalesce(reach,0))                                          AS reach,
         sum(coalesce(impressions,0))                                    AS impressions,
         sum(coalesce(link_clicks,0))                                    AS link_clicks,
         sum(coalesce(likes,0)+coalesce(comments,0)+coalesce(shares,0)+coalesce(saves,0)) AS engagement,
         nullif(sum(coalesce(impressions, reach, 0)),0)                  AS denom
  FROM latest GROUP BY platform
),
rows AS (
  SELECT platform, 'reach'::metric_kind          AS metric, reach::numeric                       AS v FROM agg
  UNION ALL SELECT platform, 'impressions',      impressions::numeric                            FROM agg
  UNION ALL SELECT platform, 'link_clicks',      link_clicks::numeric                            FROM agg
  UNION ALL SELECT platform, 'engagement_rate',  round(engagement::numeric / denom, 4)           FROM agg WHERE denom IS NOT NULL
)
INSERT INTO metric_rollup (brand_id, platform, metric, period_start, period_end, actual_value)
SELECT :brand, platform, metric, :p_start, :p_end, v FROM rows
ON CONFLICT (brand_id, COALESCE(platform::text,'group'), metric, period_start, period_end)
DO UPDATE SET actual_value = EXCLUDED.actual_value, computed_at = now();

-- ── Scoreboard: latest actual vs active target, per metric ───────────────────
CREATE OR REPLACE VIEW v_scoreboard AS
WITH latest_rollup AS (
  SELECT DISTINCT ON (brand_id, COALESCE(platform::text,'group'), metric)
         brand_id, platform, metric, actual_value, period_end
  FROM metric_rollup
  ORDER BY brand_id, COALESCE(platform::text,'group'), metric, period_end DESC
)
SELECT t.brand_id, t.platform, t.metric, t.target_value, t.is_guardrail,
       lr.actual_value,
       CASE
         WHEN lr.actual_value IS NULL THEN 'behind'
         WHEN t.is_guardrail AND lr.actual_value > t.target_value THEN 'breach'
         WHEN t.is_guardrail THEN 'on_track'
         WHEN lr.actual_value >= t.target_value THEN 'ahead'
         WHEN lr.actual_value >= 0.8 * t.target_value THEN 'on_track'
         ELSE 'behind'
       END AS status
FROM target t
LEFT JOIN latest_rollup lr
  ON lr.brand_id = t.brand_id AND lr.metric = t.metric
 AND COALESCE(lr.platform::text,'group') = COALESCE(t.platform::text,'group')
WHERE t.active;

-- ── HITL health: exact latency / kill / edit from the audit columns ──────────
CREATE OR REPLACE VIEW v_hitl_health AS
SELECT brand_id,
       avg(approval_seconds)::int                              AS avg_approval_seconds,
       round(count(*) FILTER (WHERE verdict='kill')::numeric
             / nullif(count(*) FILTER (WHERE verdict IS NOT NULL),0), 3) AS kill_rate,
       round(count(*) FILTER (WHERE was_edited)::numeric
             / nullif(count(*) FILTER (WHERE verdict IS NOT NULL),0), 3) AS edit_rate,
       count(*) FILTER (WHERE verdict IS NOT NULL)             AS reviewed
FROM content_item
WHERE reviewed_at > now() - interval '7 days'
GROUP BY brand_id;

-- ── Activity stream: content_event newest first ──────────────────────────────
CREATE OR REPLACE VIEW v_activity AS
SELECT ci.brand_id, ce.content_item_id, ce.event_type, ce.actor, ce.actor_id,
       ce.at, ci.kind, ci.platform
FROM content_event ce
JOIN content_item ci ON ci.id = ce.content_item_id
ORDER BY ce.at DESC;
