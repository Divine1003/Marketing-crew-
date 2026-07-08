# Plural Marketing Crew — build summary & bring-up runbook

Single-brand v1 (Plural Health). This is the consolidated state of the build and
the ordered path to go live. Per-stream detail lives in `tools/run-states/`.

## What this is
An autonomous marketing crew for Plural Health: it scans, drafts, and stages
content; routes time-sensitive reactive items to a human via a fast-lane card;
keeps a full content ledger; surfaces an ops console; and proposes weekly
strategy tweaks — all under a Floor-1 rule (nothing posts automatically; humans
post via native composers).

## Status at a glance
The **green spine is built and offline-validated**: Track-0 scaffolded, Streams
A–H implemented, Stream I deferred. Nothing has touched live infrastructure yet —
no DB, gateway, fetchers, analytics, or bot. Validation is offline only:
`python tests/run_all.py` runs **161 checks** (B 24 · C 25 · D 17 · E 23 · G 26 ·
F 25 · H 21) plus Stream A's `--dry-run` migrate/seed. All green.

Repo: ~76 files, ~40 Python modules, one run-state per stream.

## What each stream does (built)
- **Track-0** — approvals/accounts/infra checklist; pgvector ≥ 0.5.0 hard dep noted.
- **A — spine & ledger.** Canonical Postgres+pgvector DDL, forward-only migration
  runner (checksum-locked), seeder (brand + canon + targets), pluggable embedder.
- **B — crew runtime & gateway.** Model client always POSTs to the LiteLLM gateway
  (`ANTHROPIC_BASE_URL`); role→alias routing; capability flags clamped per alias;
  agent tool-loop; the content ledger (full item lifecycle, canon retrieval, HITL).
- **C — scanning & scoring.** Hourly scan over four buckets; DETERMINISTIC no-go
  screen runs first; per-type rubric scoring; surfaces candidates as drafted items.
  Misinformation never auto-surfaces.
- **D — content pipeline.** Per-platform final captions with the link rule enforced
  (X/LinkedIn/IG no body link; FB body); exact-dimension media (Pillow); weekly pack
  + staging index 1:1 with items. Video deferred.
- **E — Floor-1 publishing loop.** The staging runbook humans schedule/post from; the
  decision round-trip (approve/kill/schedule → content_event + status; killed keep a
  reason; scheduled carry scheduled_for); the Friday "pack ready" ping.
- **G — dashboard & analytics.** Idempotent rollups (latest-snapshot-per-item +
  upsert); scoreboard actual-vs-target with guardrail ceilings; HITL latency/kill/edit
  from the audit log; the rendered ops console; `rollups.sql` views for live.
- **F — reactive lanes & fast-lane.** Routes trend/reply/event; reply lane gates on
  half-life, daily cap, no-go screen (before+after drafting), and variation; the
  mobile approval card (SLA timer, approve/edit/kill); approve = posted.
- **H — optimizer (recommend-only).** Objective = engagement per unit approval effort;
  bounded metric-citing proposals; cap; guardrail breach suppresses growth; off-limits
  (no-go/reply-cap/budget) refused; nothing auto-applies.
- **I — Meta DM API.** Deferred until inbound volume justifies; seams left in place.

## Dispatch / dependency order
```
Track-0 ∥ (day 1; gates G-analytics + I)
A ──► B ──► ┌─ C ─┐
            ├─ D ─┤──► E ──► G ──► F ──► H ──► (I deferred)
            └─────┘
```

## Live bring-up runbook (the next steps)
Each step turns one run-state's PENDING block green against real infrastructure.
Work top-down; A and B gate everything.

1. **Track-0 (parallel, gates the rest).** Provision the DigitalOcean droplet +
   Managed Postgres with pgvector ≥ 0.5.0; stand up the LiteLLM gateway and set
   `ANTHROPIC_BASE_URL`; secure platform accounts/access; decide analytics access
   method; obtain bot token (Telegram/Slack).
2. **A — apply the ledger.** Set `DATABASE_URL`; `python db/migrate.py`; then
   `EMBEDDINGS_PROVIDER=gateway python db/seed.py`. Confirm hnsw indexes need
   pgvector ≥ 0.5.0 (else switch to ivfflat). Ratify the draft target VALUES first.
3. **B — gateway live.** Verify routing in the proxy logs; do a real non-Claude model
   swap by config; confirm a DB round-trip and real-embedding canon search.
4. **C — real scanning.** Wire the RSS feeds, the Playwright scrape, and a cheap X
   read-API; persist scan_item/content_item; install the Lagos business-hours cron.
5. **D — real drafting.** Implement the image-gen hook; run captions through the live
   draft model; persist content_media + caption. (Video stays deferred.)
6. **E — publishing loop live.** Round-trip decisions against the DB; wire a real
   notifier; host the runbook; add the Friday pack→submit→runbook→ping cron.
7. **G — analytics live.** Lock the analytics access method (confirm §8.3); wire the
   source; run `rollups.sql` + views; nightly ingestion cron; confirm `from_ledger`
   matches the pure-function output; ensure `external_post_id` is captured at post time.
8. **F — fast lane live.** Implement the bot transport + button callbacks; persist via
   the DB; inject the real drafter + no-go screen; add SLA escalation.
9. **H — optimizer live.** After a few weeks of history: Sunday cron builds the
   scoreboard → proposes → writes the artifact → pings; human approval → apply →
   strategy feeds next week's drafting. Calibrate thresholds on real data.
10. **I — DM pivot (deferred).** Trigger only when inbound volume justifies; needs
    Meta App Review + Tech Provider.

## Open confirms to ratify (plan §8)
1. v1 platform set — all four vs B2B-leaning LinkedIn+X (affects targets + scanner).
2. Clinical-question boundary — may the brand ever reply to a clinical question, even
   to redirect? Governs the reply drafter and what the no-go screen kills.
3. Analytics ingestion method — native export vs read-only API vs unified provider.
4. SLA / daily reply cap / quiet-hours numbers (currently illustrative defaults).
Plus: ratify the draft target VALUES, and the model-routing thresholds for cheap models.

## Decisions made during the build (reversible; flagged in run-states)
- Schema fixes folded into A: `awaiting_review_at`; partial unique target index;
  non-event platform CHECK; `window`→`window_kind` (WINDOW is a reserved word).
- Reply base risk lowered 0.40→0.25 so clean replies can clear the cap.
- No-go patterns are conservative drafts (kill individualised-clinical asks) — ratify
  with confirm §8.2.
- Package dirs `surfaces/pack_index/` and `surfaces/fastlane_bot/` use underscores so
  they import as modules (plan wrote hyphens).
- Added `link_url` to the pack index row so the runbook can show the exact link to place.

## Run it (offline, no DB/network)
```bash
python db/migrate.py --dry-run
python db/seed.py --dry-run
python tests/run_all.py
```
