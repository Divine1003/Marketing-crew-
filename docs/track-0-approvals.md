# Track-0 — Approvals, accounts & infra

Parallel to everything; **start day 1**. None of Floor-1 needs these, but they run
on platform timelines we don't control and they gate Stream G (analytics access)
and Stream I (DM API). File them now or they become the critical path.

Owner: ______   Started: ______

---

## A. Platform approvals (long lead — file first)

> The v1 platform set is an open confirm (all four vs a B2B-leaning LinkedIn + X).
> File for whatever set v1 will publish to; analytics access (read-only) is the
> piece that matters earliest, ahead of any publishing API.

| Platform | What to request | Why / gates | Ref # | Status |
|---|---|---|---|---|
| LinkedIn | Marketing Developer Platform / Community Management API access for the **Company Page** | read-only Page analytics (Stream G); later org-page posting if we ever leave Floor-1 | | ☐ |
| Meta (IG + FB) | App Review + **Tech Provider** status; request analytics read scopes; messaging scopes flagged for Stream I | Page/IG insights for Stream G; 24h-window DM + human-agent handover for Stream I | | ☐ |
| X / Twitter | Developer account + project; note read-tier limits & per-pull metering | scan reads are cheaper via a 3rd-party read API than the metered firehose; analytics read for Stream G | | ☐ |

Notes:
- These are **read-analytics-first**. Publishing APIs are not needed in v1 (Floor-1
  is human-via-native-composer). Don't block on publishing approval.
- X: confirm whether the account already has native desktop scheduling (free vs
  X Pro $8/mo) — that's a Floor-1 operational check, recorded here for visibility.

## B. Account & admin prerequisites

- ☐ Confirm **page-admin rights** for the operator account on: LinkedIn Company
  Page, Facebook Page, connected Instagram Business/Creator account.
- ☐ Meta Business Suite set up; FB + IG connected under it.
- ☐ Bookmark native composers: Meta Business Suite Planner, LinkedIn page composer,
  x.com composer.
- ☐ Dedicated Google Drive for raw footage shared to the crew service account.

## C. Infra — the always-on spine (DigitalOcean)

- ☐ Provision a droplet for the spine (orchestrator, scanner, surfaces, dashboard).
- ☐ Provision **Managed PostgreSQL 16** with the **pgvector** extension available.
- ☐ Confirm pgvector version supports **hnsw** indexes (≥ 0.5.0) — the ledger uses
  `USING hnsw (...)`. If the managed version is older, either upgrade or switch the
  two embedding indexes to `ivfflat` in a follow-up migration.
- ☐ Network: restrict Postgres to the droplet's VPC / trusted IPs; no public DB.
- ☐ Record connection details into the spine's secret store; populate `.env`
  (`DATABASE_URL`, see `.env.example`).
- ☐ GPU burst tier — **deferred**. Not provisioned in v1 (model compute is
  Anthropic's). Park Lightning AI / DO GPU for content-gen + self-hosted later.

## Acceptance criteria (Track-0 done)

- [ ] `psql "$DATABASE_URL" -c "SELECT 1"` connects to managed Postgres.
- [ ] `CREATE EXTENSION IF NOT EXISTS vector;` succeeds on that database.
- [ ] pgvector version recorded and confirmed ≥ 0.5.0 (hnsw) — or migration
      adjusted to ivfflat with a note.
- [ ] All three approval requests filed with reference numbers recorded above.
- [ ] Page-admin rights confirmed on every v1 property.

Run-state: `tools/run-states/track-0.md`
