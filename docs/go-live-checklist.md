# Plural Marketing Crew — Go-Live Checklist

Ordered bring-up runbook. Every item here is a **live** step — the code is built and
offline-validated (161 checks green via `python tests/run_all.py`); this is what turns
it on against real infrastructure. Items are drawn from each stream's run-state
`PENDING — live` block.

**Dependency order:** Track-0 ∥ → A → B → (C ∥ D) → E → G → F → H. Stream I (Meta DM
API) is deferred. **Do not start a phase until the previous phase's GATE passes.**

**How to use:** work top to bottom. Each phase ends in a GATE — a concrete check that
must pass before moving on. Tick boxes as you go; the run-states hold the detail.

---

## Ratified parameters (locked — build to these)
- Platforms: all four (LinkedIn, X, Instagram, Facebook). Publish + targets on all four;
  reactive mention/reply scanning on X + LinkedIn only in v1 (IG/FB publish-only).
- Content boundary: **NO clinical/health advice, ever, even to redirect.** Operational/
  product Q&A allowed.
- Analytics: **native per-post export (CSV)**; no analytics API in v1.
- Reply SLA: **15 min target / 30 min hard limit.** Daily reply cap: **5.**
- Hours: Africa/Lagos, **Mon–Fri 08:00–19:00 WAT** (last scan in the 6pm hour; idle at 7pm).
- Publishing is Floor-1: agent drafts, **human posts via native composers.** No publish APIs.
- Optimizer is recommend-only; cannot touch the no-go list, reply cap, or budget.

---

## Phase 0 — Track-0: approvals, accounts, infra (start first; runs in parallel)

**Approvals & accounts (long lead — file first)**
- [ ] File LinkedIn / Meta / X access requests; record reference numbers.
- [ ] Confirm **page-admin rights** on every v1 property: LinkedIn Company Page,
      Facebook Page, connected Instagram Business/Creator account, X account.
- [ ] Confirm X account has native scheduling available (free vs paid tier).
- [ ] Dedicated Google Drive for raw footage shared to the crew service account.

**Infra — the always-on spine (DigitalOcean)**
- [ ] Provision a droplet (orchestrator, scanner, surfaces, dashboard).
- [ ] Provision **Managed PostgreSQL 16** with **pgvector**.
- [ ] Confirm pgvector **≥ 0.5.0 (hnsw-capable)** — HARD dependency. If lower, plan the
      ivfflat fallback before Phase 1 (Stream A uses hnsw indexes).
- [ ] Lock the DB to the droplet VPC / trusted IPs; no public Postgres.
- [ ] Create the secret store; populate `.env` (`DATABASE_URL`, `ANTHROPIC_BASE_URL`,
      model keys, bot tokens later). See `.env.example`.

**GATE 0 — infra ready**
- [ ] `psql "$DATABASE_URL" -c "SELECT 1"` connects.
- [ ] `CREATE EXTENSION IF NOT EXISTS vector;` succeeds; version recorded ≥ 0.5.0.
- [ ] All approval requests filed with reference numbers; page-admin confirmed everywhere.

---

## Phase 1 — Stream A: schema & seed  *(needs GATE 0)*

- [ ] `python db/migrate.py` applies `0001_init`; all tables/enums/indexes exist.
- [ ] hnsw indexes build (pgvector ≥ 0.5.0).
- [ ] `EMBEDDINGS_PROVIDER=gateway python db/seed.py` (real vectors via the gateway —
      may run after Phase 2 if you prefer; offline provider works for a first pass).

**GATE 1 — spine seeded**
- [ ] `SELECT count(*) FROM brand_canon WHERE active` = 18; embeddings non-null.
- [ ] `SELECT count(*) FROM target WHERE active` = 13; `target_active_uniq` holds.
- [ ] Re-run `seed.py` → canon versions bump, still exactly one active row per logical key
      (idempotent re-seed).

---

## Phase 2 — Stream B: model gateway & runtime  *(needs GATE 1)*

- [ ] Start LiteLLM: `litellm --config gateway/litellm-config.yaml --port 4000`;
      set `ANTHROPIC_BASE_URL` to the proxy.
- [ ] Real agent call routes through LiteLLM — **verify in the proxy logs** (not just a
      200 back).
- [ ] Repoint an alias to a non-Claude model in the gateway config and re-run — confirm
      model swap is config-only (crew logic unchanged).
- [ ] `Ledger.connect()` against the Phase-1 DB; round-trip one item through the full
      lifecycle (draft → review → schedule → posted), events land in `content_event`.
- [ ] `search_canon()` returns sensible neighbours with real gateway embeddings.

**GATE 2 — brain online:** an agent call is logged in the proxy, a ledger round-trip
persists, and canon search returns real neighbours.

---

## Phase 3 — Streams C & D (parallel)  *(needs GATE 2)*

**Stream C — scanning & scoring**
- [ ] Wire real fetchers: RSS → the health-news feeds; implement the scrape (headed
      Playwright, reads only) and the cheap X read-API provider in `scanner/sources.yaml`.
- [ ] Run against the DB: `scan_item` + surfaced `content_item` rows persist; `origin_scan_id`
      links surfaced items to their scan row; no-go hits recorded, never surfaced.
- [ ] Install the business-hours cron (Lagos): hourly Mon–Fri 08:00–18:00 WAT, e.g.
      `0 8-18 * * 1-5` (server in WAT, or offset from UTC); `scanner/scan.py` self-gates.

**Stream D — content pipeline**
- [ ] Implement the real image-generation hook behind `media.ensure_media` (image API /
      GPU-burst); dimensions stay enforced.
- [ ] Run captions through the live gateway (draft role) with the seeded brand voice — not a mock.
- [ ] Run against the DB: `content_media` rows + `content_item` caption/link updates persist;
      pack index is 1:1 with content items.
- [ ] (Deferred) video assembly from Drive footage — leave for a later iteration.

**GATE 3 — inputs & drafts real:** a live scan surfaces real candidates to the DB, and a
real pack (captions + spec-sized media) assembles from them.

---

## Phase 4 — Stream E: Floor-1 publishing loop  *(needs GATE 3)*

- [ ] Decision round-trip against the DB: approve/kill writes `content_event` + status;
      killed rows keep a reason; scheduled rows carry `scheduled_for`.
- [ ] Real notifier: wire `ConsoleNotifier` → Slack/Telegram webhook (Track-0 token).
- [ ] Host the runbook where ops can open it (static page is generated; serving it is the step).
- [ ] Friday cron: assemble pack (D) → `submit_for_review` → build runbook → send pack-ready ping.

**GATE 4 — humans can act:** a staged pack lands in the runbook, a review decision
persists to the ledger, and the pack-ready ping arrives.

---

## Phase 5 — Stream G: dashboard & analytics  *(needs GATE 4)*

- [ ] Analytics source: native per-post **CSV export** flow (confirmed §8.3) — where ops drop it,
      how ingest picks it up.
- [ ] Run `dashboard/rollups.sql` + the views against the DB; confirm `from_ledger()` reads
      match the pure-function output; upsert idempotency holds on the real unique index.
- [ ] **`external_post_id` capture:** verify items carry it (set at `mark_posted`) so analytics
      rows resolve to content items. Without this, ingestion can't match.
- [ ] Nightly ingestion cron (Lagos TZ): ingest export → `recompute_rollups` → rebuild
      `console.html`.
- [ ] Host the console (read-only; approve/kill live on F's bot).

**GATE 5 — the loop sees itself:** a nightly pull produces a scoreboard with real actuals
and HITL health from the audit log; re-running the pull yields identical rollups.

---

## Phase 6 — Stream F: reactive lanes & fast-lane bot  *(needs GATE 5)*

- [ ] Real bot transport: implement Telegram/Slack send + inline-button callbacks →
      `apply_card_action`, using Track-0 tokens.
- [ ] Run against the DB: `review` / `mark_posted` / `expire` / `add_event_detail` persist;
      `reply_cap_ok` counts real posted replies on Africa/Lagos day boundaries.
- [ ] Wire the real drafter (D's caption role via the gateway) + the real scanner no-go screen
      into the router (both injected today).
- [ ] SLA escalation: notify when a card crosses its 30-min deadline (ties to `notify.py`).

**GATE 6 — reactive engine live:** a real reply candidate produces a phone card with the
original-post link within the half-life window; approve records `posted_at`; the 6th reply
of the day is blocked.

---

## Phase 7 — Stream H: optimizer  *(needs GATE 5 + accrued history)*

- [ ] Let it run: accrue a few weeks of `metric_rollup` + `hitl_health` before trusting proposals.
- [ ] Weekly cron (Sun, Lagos TZ): build scoreboard → `propose` → write the artifact →
      ping the human.
- [ ] On approval, `apply_proposal` → save strategy; **wire the strategy config into the
      drafter (D/F)** so approved levers shape next week's drafts (the read-side hook is the work).
- [ ] Calibrate the lever map + thresholds (kill_rate 0.20, latency 1800s, max 3 proposals)
      on real data.

**GATE 7 — advisory loop closed:** a weekly proposal artifact cites real metrics, respects the
cap and guardrails, and an approved lever visibly changes next week's drafting config.

---

## Cron schedule (all Africa/Lagos)
| Job | Cadence | Stream |
|---|---|---|
| Scan | hourly, Mon–Fri 08:00–18:00 | C |
| Weekly pack + pack-ready ping | Fri | E |
| Analytics ingest → rollups → console | nightly | G |
| SLA escalation check | every few min during hours | F |
| Optimizer proposals | weekly (Sun) | H |

## Secrets / `.env` (fill as phases unlock them)
`DATABASE_URL` (Phase 0) · `ANTHROPIC_BASE_URL` + model keys (Phase 2) · analytics export
path (Phase 5) · Slack/Telegram webhook + bot token (Phases 4/6) · Google Drive service
account (footage, later). Keep everything in the droplet secret store; never in the repo.

## End-to-end smoke test (before declaring go-live)
- [ ] Trend scanned → surfaced → drafted → carded → **you** post via native composer → mark
      posted → appears in tomorrow's console with real analytics.
- [ ] Reply candidate → card with link inside SLA → approve → `posted_at` recorded.
- [ ] A no-go (clinical) item is scanned → killed → never surfaced.
- [ ] Kill a drafted item → it stays with its reason and shows in the activity stream.

## Go / no-go
Ship only when GATES 0–6 pass and the smoke test is green. H can trail (it needs history).

## Rollback / kill-switches
- [ ] Pause scanning: disable the C cron (no new candidates surface).
- [ ] Freeze publishing: it's already manual — stop posting; drafts simply queue.
- [ ] Reply lane off: set `daily_reply_cap: 0` (every reply blocks) or disable the bot.
- [ ] Bad drafts: fix the seeded canon (voice/no_go) and re-seed — no code deploy needed.

## Post-launch — first two weeks to watch
- [ ] HITL health: kill rate and approval latency (high kill rate = voice/no_go needs tuning).
- [ ] Reply cap friction: is 5/day right, or does the SLA get missed at that volume?
- [ ] Guardrails: unfollow rate / negative sentiment — the optimizer suppresses growth if breached.
- [ ] Ratify the draft **target values** in `canon/targets.yaml` once real baselines exist
      (the only open item left; no code change needed — the optimizer reads whatever's seeded).
