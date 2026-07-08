# Run-state — Stream G (dashboard + analytics ingestion)

> Append-only; must survive a context reset. Calibrated honesty: done vs pending.

## Status: BUILT & OFFLINE-VALIDATED — live run PENDING (needs A's DB + Track-0 analytics access)

Ingestion, rollups, the scoreboard/HITL/activity computation, and the rendered
ops console exist and pass a 26-check offline suite. No live analytics pull and
no DB read/write have run; correctness is proven on the pure computation layer
plus a fake ledger, and the SQL is balance-checked only.

## Deliverables — state
- [x] `dashboard/metrics.py` — pure metric computation: engagement, engagement_rate,
      latest-per-item, post-metric rollups, scoreboard (with guardrail ceilings),
      HITL health, activity stream. This is the testable mirror of rollups.sql.
- [x] `dashboard/ingest.py` — CSVExportSource (native export, the Floor-1 default) +
      ApiSource stub; post-snapshot ingestion (resolves external_post_id→item);
      idempotent rollup recompute; account-level rollup ingestion.
- [x] `dashboard/rollups.sql` — authoritative server-side recompute (INSERT…SELECT
      … ON CONFLICT, idempotent) + `v_scoreboard`, `v_hitl_health`, `v_activity`.
- [x] `dashboard/console_data.py` — view-model assembler: `assemble()` (pure) and
      `from_ledger()` (live). Attention band with SLA + most-overdue hero; impact.
- [x] `dashboard/render.py` — renders the view-model into `console.html` (the desktop
      monitor), styled with the design-mockup tokens; sidecar `console-data.json`.
- [x] `crew/ledger.py` — added item_id_by_external, upsert_rollup (idempotent),
      snapshots_in_period, recent_events, attention_items.

## Verified OFFLINE (pure functions + fake ledger)
- [x] **scoreboard shows actual-vs-target per metric**, incl. guardrail breach when
      actual exceeds the ceiling. (acceptance)
- [x] **activity stream reflects content_event** (newest first, limited). (acceptance)
- [x] **latency / kill / edit derive from the audit columns**, not guesses. (acceptance)
- [x] **ingestion idempotent**: re-running the same export → identical metric_rollup;
      a newer snapshot wins (latest-per-item). (acceptance)
- [x] CSV ingest resolves matched posts, skips unmatched; account rollups upsert
      with group→null platform.
- Rendered sample: `/mnt/user-data/outputs/sample-console/console.html`
  (13 metrics, attention band, 1 guardrail breach).

## PENDING — live
- [ ] Track-0 analytics access decision (open confirm §8.3): native per-post export
      (CSV) vs read-only analytics API vs unified provider — wires the real source.
- [ ] Run rollups.sql + views against A's DB; confirm `from_ledger()` reads match the
      pure-function output; confirm upsert idempotency on the real unique index.
- [ ] Nightly ingestion cron (Lagos TZ) → recompute_rollups → rebuild console.html.
- [ ] Host the console; the approve/kill controls are F's mobile bot, not this page.
- [ ] external_post_id capture: items must carry it (set at mark_posted) for the
      analytics match to resolve — verify the posting runbook records it.

## Notes / seams
- SLA is 30 min (target 15), resolved §8.4; the console reads it from `sla_minutes`
  and flags `over_sla` in the attention band.
- Account-level metrics (follower_growth, inbound_dms, conversions, unfollow_rate,
  negative_sentiment) are NOT in per-post analytics — they come from the account
  export straight into metric_rollup. Post-derived metrics come from snapshots.

## Next
- Per dispatch order: Stream F (reactive lanes + mobile fast-lane approval card) —
  needs C and E; consumes the attention band this console surfaces. Then H (optimizer,
  needs G + history). I deferred.

## UPDATE — confirms resolved (§8)
- Analytics ingestion = **native per-post export** (CSVExportSource); the API path stays
  stubbed for v1. Console default SLA set to **30 min** (reply limit); target 15.
