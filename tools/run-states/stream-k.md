# Stream K — Analytics and console part two (run state)

Dispatched 2026-07-16. Working repo: `c:\Users\HP\Desktop\plural-marketing-crew`.
Built the §7 analytics logic and proved it against the fake ledger; live ingestion (real exports /
analytics API) is PENDING Track 0.

## Pre-flight (reported)

The old `dashboard/` (ingest.py, metrics.py, rollups.sql, console_data.py) exists and is green in
`test_dashboard` — left untouched. Stream K adds `dashboard/analytics.py` for the new §8 done-when
against the §7 schema. Migration `0003_analytics.sql` adds the tables §7 deferred to K.

## Done (offline, verified) — `tests/test_stream_k.py` = 14 passed, 0 failed

- **`dashboard/analytics.py`**:
  - **Repeatable ingestion.** `ingest_snapshot` upserts (keyed content_item + captured_at + metric);
    a nightly re-run does not duplicate. `recompute_rollups` overwrites the same rollup rows, so it is
    idempotent.
  - **No number blends audiences.** Rollups are keyed by `(period, audience, metric)`; a snapshot with
    an unknown audience is left OUT, never averaged in. `rollups_by_audience` returns trade and public
    as separate numbers.
  - **Post resolution, never a zero.** A reply uses its pasted link. A scheduled own-page post is found
    after its scheduled time by matching the caption on our own public page. After a set number of
    attempts with no match it returns `not_found_ask_person` and sets `link_pending` — it does not
    fabricate a zero snapshot.
  - **Four HITL counters, kept separate:** nobody opened it · opened and undecided · approved and never
    posted · approved and never applied (the last from the proposal table). An average would hide all four.
  - **Scoreboard:** per (audience, metric) value, distance from target, and change on last period —
    every row names its audience.
- **Migration `0003_analytics.sql`** — `performance_snapshot` (UNIQUE on content_item+captured_at+metric
  → repeatable) and `metric_rollup` (UNIQUE on period+audience+metric → idempotent, audience-split);
  wires `proposal.rollup_id` to a real rollup FK.
- Fake ledger gained `performance_snapshot`/`metric_rollup`/`proposal` stores + idempotent
  `upsert_snapshot`/`upsert_rollup`/`add_proposal` + `target`.
- Full offline gate → ALL SUITES PASSED (analytics 14; A 67, B 33, C 23, D 15, E 18, F 21, G 19, H 16,
  I 19, J 14, + prior).

## §8 "done when" — status

- [x] ingestion is repeatable — verified (re-ingest = no duplicate; re-rollup = same rows).
- [x] no number blends audiences — verified (per-audience rollups; unknown audience excluded).
- [x] a post we cannot find says so rather than reporting zero — verified.
- [x] the four HITL failure counters appear separately — verified.

## PENDING / flagged

- **Live ingestion source** is Track 0's decision: native per-post CSV export vs a read-only analytics
  API (`decisions.md` §7 leaves it open pending platform approvals). `analytics.py` takes records/pages
  as input; the CSV/API adapters + the nightly cron are the Track-0 + scheduler step. The old
  `dashboard/ingest.py` has `CSVExportSource`/`ApiSource` stubs to build on.
- The desktop console (Next.js) that renders the scoreboard/attention-band/lead-funnel is PENDING
  Track 0 (same as Stream C/I). The numbers it shows are computed here.
- `0003_analytics.sql` verified structurally; applying it to a live Postgres is PENDING Track 0.
