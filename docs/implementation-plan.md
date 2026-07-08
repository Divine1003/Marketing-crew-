# Plural Marketing Crew — Implementation Plan & Dispatch Map

Single-brand (Plural Health). Floor-1 publishing, full reactive fast lane, recommend-only optimizer.
This document is the master spec. It is decomposed into **streams** sized for one loop-prompt dispatch each.

---

## 0. How to use this document

- The build is **Track-0 + Streams A–I**. Each stream is one dispatchable unit. Dispatch in the order in §5.
- Every dispatch **inherits the Locked Decisions (§1)** — paste the relevant ones into the prompt's locked-decisions block.
- Each stream lists: scope · pinned paths (Step 0) · depends-on · deliverables · acceptance criteria · run-state.
- Use the dispatch template in §6. Per house convention: **create the run-state doc first** ("does not exist yet; append; must survive a context reset"), pin exact paths in Step 0, no prose addressed to the operator inside dispatches, calibrated honesty.
- This is a **greenfield repo**, so the integration-lane self-merge rules do not apply. Use feature branches + acceptance-gated commits, run-state tracked.

### Proposed on-disk layout (Windows Git Bash; `~/projects` = `/c/Users/USER/projects`)

```
~/projects/plural-marketing-crew/
  crew/            agents, orchestration loop, scoring rubrics
  gateway/         litellm config (the ANTHROPIC_BASE_URL seam)
  db/              schema.sql, migrations/
  pipeline/        caption drafting, per-platform media sizing
  scanner/         scan sources + score + no-go screen
  surfaces/        fast-lane bot (Telegram/Slack), weekly content-pack assembler
  dashboard/       ops console (reads ledger + analytics)
  optimizer/       targets vs actuals, weekly proposals
  canon/           voice.md, no_go.md, locked_decisions.md, targets.yaml
  tools/run-states/  externalized run-state docs (one per stream)
  docs/            this plan, lane contracts
```

---

## 1. Locked decisions (inherited by all dispatches)

- **Brand scope:** Plural Health only. `brand_id` seam present everywhere; multi-brand is an INSERT, not a migration.
- **Publishing:** Floor-1 — agent drafts, **human posts/schedules manually via native composers**. No publishing APIs in v1.
- **Reactive engine:** full fast lane committed — trend-own-posts + reply lane + event digest. Dedicated human(s) on the fast lane.
- **Reply lane:** human posts manually; **daily cap** on outbound brand replies; **variation** enforced; **no-go screen runs before drafting**.
- **No-go (default; human owns final list):** politics, solicitable medical advice, drug/treatment claims, competitor disputes, live tragedies/controversies. NAFDAC/PCN advertising rules apply.
- **Hosting:** DigitalOcean spine (droplet + managed Postgres w/ pgvector). GPU burst tier deferred (Lightning AI / DO GPU) for content gen + self-hosted models.
- **Model:** Claude Agent SDK harness behind a **LiteLLM gateway** (`ANTHROPIC_BASE_URL` seam) from day one, even while pointing at Claude. Claude on judgment/draft agents; cheap models routed to scan/score later. Claude-specific features (prompt caching, extended thinking) behind **capability flags**. Crew logic stays in our layer, not buried in SDK constructs.
- **Memory:** pgvector content ledger is the spine (build + own). Mem0 optional as the learned/episodic extraction layer.
- **Optimizer:** **recommend-only** in v1. Bounded action space (topic, format mix, time, hook, cadence-in-range). Objective = **engagement per unit of human approval effort**; rising kill rate / latency is penalized. Guardrail metrics included. Cannot touch no-go list, reply cap, or budget.
- **Dashboard:** purpose-built ops console (not Metabase). Mobile-first approval surface + desktop monitoring console.
- **Platforms v1:** LinkedIn + X + Instagram + Facebook (confirm if a subset is preferred — default all four).
- **Timezone:** `Africa/Lagos` (WAT). Scan hourly during business hours on business days.

---

## 2. Architecture recap

Two cadences, never sharing a runtime: a **scheduled/batch** side (Fri research, weekly content pack, Sun report — cron) and a **reactive/event-driven** side (hourly scan, fast-lane replies/trend posts, event digest — webhooks + polling). Every action the crew produces is classified into a **trust tier** — green (auto), yellow (draft + approve), red (human-only outbound engagement) — and everything outbound funnels through one approval gate. The crew writes every item it touches to the **content ledger**, which is simultaneously the memory it retrieves from, the data the dashboard queries, and the signal the optimizer learns from.

---

## 3. Ledger schema

Full DDL in `ledger_schema.sql` (Postgres 16 + pgvector). Spine = `content_item`; supporting tables: `brand`, `brand_canon`, `scan_item`, `content_media`, `event_detail`, `content_event` (state-transition audit → activity stream + exact HITL metrics), `performance_snapshot`, `target`, `metric_rollup`, `learned_memory`. Embeddings on `content_item`, `brand_canon`, `learned_memory` (hnsw / cosine). Single brand seeded; brand seam present.

---

## 4. Build streams

### Track-0 — Approvals, accounts, infra (start day 1, parallel, blocks nothing in Floor-1)
- **Scope:** file LinkedIn partner / Community API, Meta App Review + Tech Provider, X developer account (gate Streams G analytics + I). Confirm page-admin rights on all four properties; set up Meta Business Suite; provision DO droplet + managed Postgres (pgvector).
- **Paths:** `docs/track-0-approvals.md`
- **Deliverables:** approval tickets filed (dated); DO spine provisioned; Postgres reachable.
- **Acceptance:** `psql` connects to managed Postgres; `CREATE EXTENSION vector` succeeds; approval reference numbers recorded.
- **Run-state:** `tools/run-states/track-0.md`

### Stream A — Spine & ledger
- **Scope:** apply `ledger_schema.sql`; migration tooling; seed brand; load `canon/` docs into `brand_canon` (embedded); load `canon/targets.yaml` into `target`.
- **Paths:** `db/schema.sql`, `db/migrations/`, `canon/*`
- **Depends on:** Track-0 (Postgres).
- **Deliverables:** schema live; canon + targets seeded with embeddings.
- **Acceptance:** all tables exist; brand row present; `SELECT` over `brand_canon` returns embedded rows; hnsw indexes built.
- **Run-state:** `tools/run-states/stream-a.md`

### Stream B — Crew runtime & model gateway
- **Scope:** Claude Agent SDK harness; LiteLLM gateway with `ANTHROPIC_BASE_URL` pointed at it (Claude alias for v1); run-state externalization; provider-abstraction so model is config; capability-flag wrapper for Claude-only features; ledger read/write helpers.
- **Paths:** `crew/`, `gateway/litellm-config.yaml`, `crew/model.py` (gateway client), `crew/ledger.py`
- **Depends on:** A.
- **Deliverables:** crew can run an agent loop end-to-end against Claude **via the gateway**; swapping model = config change.
- **Acceptance:** an agent call routes through LiteLLM (verify in proxy logs); changing the model alias to a non-Claude entry runs without code change (smoke test); capability flags toggle prompt caching on/off.
- **Run-state:** `tools/run-states/stream-b.md`

### Stream C — Scanning & scoring (green)
- **Scope:** hourly scanner (brand/competitor mentions, health-sector news, trends/hashtags, event listings); read via browser-scrape/RSS/news APIs and cheap read APIs (never the metered X firehose at scan volume); scoring + classify; **no-go screen runs first**; write to `scan_item`; surface above-threshold candidates into `content_item`.
- **Paths:** `scanner/`, `scanner/sources.yaml`, `scanner/rubrics/`
- **Depends on:** A, B.
- **Deliverables:** scheduled scanner; scored `scan_item` rows; surfaced candidates as `content_item` (drafted).
- **Acceptance:** a scan run logs ≥N `scan_item` rows; no-go hits are recorded and never surfaced; surfaced rows carry relevance/risk/half-life; runs on Lagos-business-hours cron.
- **Run-state:** `tools/run-states/stream-c.md`

### Stream D — Content pipeline
- **Scope:** per-platform caption drafting (final, not generic); media sizing per platform spec; image generation (v1); **video assembly from Drive footage deferred**; weekly content-pack assembly from research output.
- **Paths:** `pipeline/`, `pipeline/specs.yaml` (dimensions/limits), `pipeline/pack.py`
- **Depends on:** A, B.
- **Deliverables:** captions + pre-sized media written to `content_media`; weekly pack staged in scheduling order.
- **Acceptance:** generated media match platform specs (dimensions verified); link placement set per platform (body/first_comment/bio); pack index matches `content_item` rows 1:1.
- **Run-state:** `tools/run-states/stream-d.md`

### Stream E — Floor-1 publishing loop (human runbook surfaces)
- **Scope:** assemble the weekly content pack into the staging index (Sheet or equivalent) the human schedules from; review/approve pings; status transitions (`drafted → awaiting_review → approved → scheduled`). No API posting — human uses native composers.
- **Paths:** `surfaces/pack-index/`, `surfaces/notify.py`
- **Depends on:** D.
- **Deliverables:** staging index + Friday "pack ready" ping; status round-trips back into the ledger.
- **Acceptance:** approving/killing an item in the surface writes `content_event` + updates `content_item.status`; killed rows retained with reason; scheduled rows carry `scheduled_for`.
- **Run-state:** `tools/run-states/stream-e.md`

### Stream F — Reactive lanes & fast-lane approval
- **Scope:** route surfaced candidates — trend → own-post fast lane (into E's flow, post-today); reply → draft + deep link + post-screen; event → `event_detail` digest. Build the **mobile fast-lane approval surface** (Telegram/Slack bot + card with SLA timer, approve/edit/kill); enforce daily reply cap + variation; human posts replies manually.
- **Paths:** `surfaces/fastlane-bot/`, `crew/lanes.py`
- **Depends on:** C, E.
- **Deliverables:** working fast-lane bot; three lanes routed; SLA timer + cap enforced.
- **Acceptance:** a reply candidate produces a card with original-post link + draft within the half-life window; approving records `posted_at` + `content_event`; cap blocks the (N+1)th reply of the day; event items land in the digest with deadlines.
- **Run-state:** `tools/run-states/stream-f.md`

### Stream G — Dashboard + analytics ingestion
- **Scope:** nightly analytics pull into `performance_snapshot` (native export or read-only analytics API per Track-0); `metric_rollup` computation; the ops console (scoreboard, attention band w/ SLA hero, activity stream, impact). Mobile-first approval surface is F's bot; this is the desktop monitor.
- **Paths:** `dashboard/`, `dashboard/ingest.py`, `dashboard/rollups.sql`
- **Depends on:** A (+ Track-0 analytics access); reads everything.
- **Deliverables:** console live; nightly ingestion; HITL health metrics (approval latency, kill rate, edit rate) computed from `content_event`.
- **Acceptance:** scoreboard shows actual-vs-target per metric; activity stream reflects `content_event`; latency/kill/edit derive from the audit log, not guesses; ingestion idempotent (re-run = same rollups).
- **Run-state:** `tools/run-states/stream-g.md`

### Stream H — Optimizer (recommend-only)
- **Scope:** weekly compare `metric_rollup` vs `target`; produce a **small** set of bounded proposals (topic/format/time/hook/cadence) framed as hypotheses; objective weights engagement **per unit approval effort** (penalize kill rate + latency); guardrail metrics gate proposals; human approves strategy once.
- **Paths:** `optimizer/`, `optimizer/objective.py`
- **Depends on:** G (+ a few weeks of history).
- **Deliverables:** weekly proposal artifact; applied changes flow into next week's drafting config.
- **Acceptance:** proposals cite the metric they target; change-count is capped (few-at-a-time); guardrail breach suppresses growth proposals; nothing auto-applies without approval.
- **Run-state:** `tools/run-states/stream-h.md`

### Stream I — DM API pivot (deferred)
- **Scope:** Meta messaging (Instagram/Facebook) — 24h window auto-reply + human-agent handover tag. Gated on Track-0 Meta App Review + Tech Provider. Triggered when inbound volume justifies.
- **Paths:** `surfaces/dm/`
- **Depends on:** Track-0 (Meta approval), F.
- **Acceptance:** auto-reply only within the 24h window; handover flips to human-agent track; rate caps respected; opt-out honored.
- **Run-state:** `tools/run-states/stream-i.md`

---

## 5. Dispatch order & dependencies

```
Track-0  ─────────────────────────────────────────────┐ (parallel, day 1; gates G-analytics + I)
         A ──► B ──► ┌─ C ─┐
                     ├─ D ─┤──► E ──► G ──► F ──► H ──► (I deferred)
                     └─────┘
```

- A and B are foundation; nothing real runs until both land.
- C and D run in parallel after B.
- E needs D; G needs A + Track-0 analytics access; F needs C + E; H needs G + history.

---

## 6. Loop-prompt dispatch template

```
# Dispatch: Stream <X> — <name>

## Step 0 — Pinned paths (verify before any work)
- Repo: ~/projects/plural-marketing-crew  (/c/Users/USER/projects/plural-marketing-crew)
- Work dir(s): <exact paths from the stream>
- Run-state: tools/run-states/stream-<x>.md
  → CREATE this file FIRST if it does not exist; append progress; it must survive a context reset.

## Locked decisions (inherited — do not relitigate)
<paste the relevant subset from §1>

## Scope
<the stream scope; superset of nothing prior — additive only>

## Deliverables
<from the stream>

## Acceptance criteria (self-contained, testable)
<from the stream — these gate completion>

## Notes
- Gateway is the model seam: all model calls go through LiteLLM via ANTHROPIC_BASE_URL.
- Write every item the crew touches to the ledger; record state changes in content_event.
- Calibrated honesty in the run-state: narrate what is actually done vs pending, never "as-completed."
```

---

## 7. Dashboard design notes

Full mockup: `dashboard.html` (two surfaces — mobile fast-lane card + desktop console).

- **Thesis:** this is mission control under a human bottleneck, organized by *urgency of human attention*, not chart type. The scarce resource — your attention, and the SLA clock on a fast-lane reply — is the hero, not buried in a chart grid. That ordering is the whole reason to build this instead of using Metabase.
- **Signature:** the fast-lane SLA shown as a large tabular-mono countdown with a hairline progress track that fills amber→red as it nears breach. The console literally orbits "what's burning down."
- **Type as identity:** UI in a clean grotesque/sans; **all figures and timers in tabular mono** — the control-room tell that separates it from generic dashboards. Sentence case throughout.
- **Mobile surface (the real workhorse):** the fast-lane card is where replies actually get cleared in seconds — SLA countdown, original-post context, the drafted reply, and approve/edit/kill. The desktop console is for *monitoring*, not the only way to clear the queue (or you reintroduce the latency you were avoiding).
- **HITL health is front-page, not vanity:** approval latency, kill rate, edit rate sit in the attention band because they are the health of your bottleneck — if kill rate climbs the agent is wasting your attention; if latency climbs the fast lane is backing up and replies go stale.
- **Restraint:** one bold element (the SLA hero), everything else quiet — hairline borders, generous whitespace, two type weights. Impact panel stays lean (top performer + reach-by-platform), deliberately not a wall of charts.
- **Brand seam:** the brand label top-right is a placeholder; if Apex is added later it becomes a real switcher and every number/queue is brand-scoped.

---

## 8. To confirm before/while building

RESOLVED (v1) — recorded in canon/locked_decisions.md, targets.yaml, sources.yaml, lanes.py:

- ~~Platform set for v1~~ → **all four** (LinkedIn, X, Instagram, Facebook).
- ~~No-go list / clinical boundary~~ → **no clinical or health advice, ever, even to
  redirect**; operational/product questions still allowed.
- ~~Analytics ingestion method~~ → **native per-post export** (CSV); no analytics API in v1.
- ~~Fast-lane SLA + daily reply cap + quiet hours~~ → **SLA 15–30 min** (target 15,
  limit 30); **daily reply cap 5**; **business hours Mon–Fri 08:00–19:00 WAT**.

STILL OPEN:

- Model-routing thresholds — when (and which) cheap models take scan/score off Claude.
- Target VALUES in targets.yaml are still draft starters to ratify (the platform SET is confirmed).
