# Run-state — Track-0 (approvals, accounts, infra)

> Externalized run-state. Append-only; must survive a context reset.
> Calibrated honesty: record what is actually done vs pending, never "as-completed."

## Status: NOT STARTED (scaffold only)

This file and `docs/track-0-approvals.md` exist. No real-world action has been
taken — no approvals filed, no infra provisioned. Track-0 is human/ops work that
cannot be executed from the build environment.

## Done
- [x] Track-0 checklist authored with acceptance criteria (`docs/track-0-approvals.md`).

## Pending (human/ops)
- [ ] File LinkedIn / Meta / X requests; record reference numbers.
- [ ] Provision DigitalOcean droplet + Managed Postgres 16.
- [ ] Confirm pgvector available AND hnsw-capable (≥ 0.5.0). **Hard dependency for
      Stream A**: the ledger's embedding indexes use `USING hnsw`. If older, the
      Stream-A apply must switch those two indexes to ivfflat.
- [ ] Confirm page-admin rights on all v1 properties.
- [ ] Populate `.env` with `DATABASE_URL` from the managed instance.

## Blocks
- Stream G analytics ingestion (needs read-analytics approval).
- Stream I DM API (needs Meta App Review + Tech Provider).
- Stream A *live apply* (needs the Postgres instance + pgvector). Stream A code is
  built and dry-run-validated; it just needs a database to run against.

## Open confirms touching Track-0
- v1 platform set (all four vs LinkedIn + X) — determines which approvals to file.
- Analytics ingestion method (native export vs read-only API vs unified provider).
