# Plural Marketing Crew

Autonomous marketing crew for **Plural Health** (single-brand v1, `brand_id` seam
for later). Floor-1 publishing (agent drafts, human posts via native composers),
full reactive fast lane, recommend-only optimizer. See `docs/implementation-plan.md`
for the full spec and the Track-0 + Streams A–I dispatch map.

## Layout

```
crew/        agents, orchestration loop, scoring rubrics, embeddings
gateway/     litellm config (the ANTHROPIC_BASE_URL seam)
db/          schema, migrations, migration runner, seeder, conn helper
pipeline/    caption drafting, per-platform media sizing        (Stream D)
scanner/     scan sources + score + no-go screen                (Stream C)
surfaces/    Floor-1 staging runbook + pack-ready ping (E); fast-lane bot (F)
dashboard/   ops console (reads ledger + analytics)              (Stream G)
optimizer/   targets vs actuals, weekly proposals                (Stream H)
pilot/       local pre-go-live runner: monthly calendar + research → Telegram
canon/       voice / no_go / locked_decisions / targets (human-owned)
tools/run-states/   externalized run-state docs (one per stream)
docs/        plan, lane contracts, Track-0
```

## Status

- **Track-0** — scaffolded; approvals + infra are human/ops work (not started).
- **Stream A (spine & ledger)** — built and dry-run-validated offline; live apply
  pending a Postgres+pgvector instance from Track-0.
- **Stream B (crew runtime & gateway)** — built; 24-check offline suite passing;
  live run pending the gateway + Stream-A DB.
- **Stream C (scanning & scoring)** — built; 25-check offline suite passing
  (deterministic no-go screen, classifier, rubric scorer, full scan pipeline);
  live run pending real fetchers + Stream-A DB + Lagos cron.
- **Stream D (content pipeline)** — built; 17-check offline suite passing (caption
  limits + per-platform link rules, media dimensions verified on real files, 1:1
  pack assembly); live run pending real image-gen + draft model + Stream-A DB.
- **Stream E (Floor-1 publishing loop)** — built; 23-check offline suite passing
  (decision round-trip writes content_event + status, killed rows keep a reason,
  scheduled rows carry scheduled_for; runbook surface; pack-ready ping); live run
  pending Stream-A DB + a real notifier. Sample runbook in `surfaces/pack_index/`.
- **Stream G (dashboard + analytics)** — built; 26-check offline suite passing
  (idempotent rollups + latest-wins, scoreboard actual-vs-target with guardrails,
  HITL latency/kill/edit from the audit log, rendered ops console); live run pending
  Stream-A DB + Track-0 analytics access.
- **Stream F (reactive lanes + fast-lane)** — built; 25-check offline suite passing
  (three lanes routed; reply card with original-post link + draft; approve→posted;
  daily reply cap; no-go post-screen; variation guard; SLA timer); live run pending
  Stream-A DB + a real bot transport. Sample cards in `surfaces/fastlane_bot/`.
- **Stream H (optimizer, recommend-only)** — built; 21-check offline suite passing
  (objective = engagement per approval effort; bounded metric-citing proposals; cap;
  guardrail breach suppresses growth; off-limits enforced; nothing auto-applies);
  live run pending G's rollups + weeks of history. Sample artifact in `optimizer/`.
- Stream I (Meta DM API) — deferred until inbound volume justifies it.

The green spine (Track-0 + A–H) is built and offline-validated. The §8 confirms are
resolved (all four platforms; no clinical/health advice; native analytics export;
reply SLA 15–30 min; daily cap 5; Mon–Fri 08:00–19:00 WAT) — see
canon/locked_decisions.md. Remaining work is live bring-up per each run-state, plus
ratifying draft target VALUES and the model-routing thresholds.

**Local pilot (pre-go-live):** run the crew on a laptop — the agent generates a monthly
content calendar + market-research brief and pushes them to Telegram for approval, no
Postgres needed. `python pilot/run.py --month YYYY-MM --dry-run --await` (mock) or
`--send` with tokens set. See `docs/local-pilot.md`.

Offline acceptance gate (no DB, no network): `python tests/run_all.py`
(B+C+D+E+G+F+H + pilot = 183 checks) plus Stream A's `--dry-run` runners.

See `tools/run-states/` for the honest per-stream state.

## Stream A — run it

Prereqs: Python 3.12, and (for live apply) PostgreSQL 16 with pgvector ≥ 0.5.0.

```bash
pip install -r requirements.txt
cp .env.example .env        # then fill DATABASE_URL

# offline — no DB needed, validates the whole pipeline:
python db/migrate.py --dry-run
python db/seed.py --dry-run

# live — needs DATABASE_URL pointing at the managed Postgres:
python db/migrate.py                         # apply the ledger
EMBEDDINGS_PROVIDER=gateway python db/seed.py # seed brand + canon + targets (real vectors)
```

`EMBEDDINGS_PROVIDER` defaults to `offline` (deterministic, network-free, **dev/CI
only** — no semantic meaning). Use `gateway` against a running LiteLLM proxy for
real embeddings; keep `EMBEDDINGS_DIM` in sync with `vector(N)` in the schema.

## Conventions

- Migrations are **immutable + forward-only**. Never edit an applied migration;
  add a new one. The runner enforces this via checksums.
- `canon/` is the source of truth for voice, no-go, locked decisions, and targets;
  re-seeding makes the DB match the files (versioned, last-write-active).
- The model is a config choice via the LiteLLM gateway, not hardcoded in crew code.
