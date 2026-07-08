# Run-state — Stream A (spine & ledger)

> Externalized run-state. Append-only; must survive a context reset.
> Calibrated honesty: record what is actually done vs pending, never "as-completed."

## Status: BUILT & DRY-RUN-VALIDATED — live apply PENDING (needs DB from Track-0)

All Stream-A code exists and the no-DB pipeline runs clean. The live
acceptance criteria cannot be ticked until a Postgres+pgvector instance exists
(Track-0). Nothing here has been run against a real database.

## Deliverables — state
- [x] `db/migrations/0001_init.sql` — canonical ledger DDL (all tables, enums,
      indexes, trigger, brand seed).
- [x] `db/schema.sql` — generated snapshot of 0001 (reference/diffing).
- [x] `db/migrate.py` — forward-only runner; tracks applied files + checksums in
      `schema_migration`; `--dry-run` / `--status`.
- [x] `db/conn.py` — env-driven DSN (`DATABASE_URL` or `PG*`).
- [x] `db/seed.py` — seeds brand; loads canon (embedded, versioned re-seed);
      loads targets. `--dry-run` exercises parse/validate/embed with no DB.
- [x] `crew/embeddings.py` — pluggable embedder; gateway provider + deterministic
      offline provider (default) so seeding runs network-free.
- [x] `canon/` — voice.md, no_go.md, locked_decisions.md, targets.yaml (drafts,
      human-owned).

## Verified OFFLINE (in build env, no DB/network)
- [x] All Python compiles (`py_compile`).
- [x] `migrate.py --dry-run` discovers 0001 + checksum.
- [x] `seed.py --dry-run`: parsed **18 canon rows** (locked_decision=10, no_go=7,
      voice=1), generated **18 embeddings @ dim 1024**, validated **13 target
      rows** (v1, 2 guardrail) across 5 scopes. Enum validation against the
      schema's enum sets passed.
- [x] SQL structural checks: paren-balanced, `$$` even, fix markers present.

## PENDING — live acceptance (run once Track-0 Postgres exists)
- [ ] `python db/migrate.py` applies 0001; all tables/enums/indexes exist.
- [ ] hnsw indexes build (depends on pgvector ≥ 0.5.0 — see Track-0).
- [ ] `python db/seed.py` (with `EMBEDDINGS_PROVIDER=gateway` for real vectors)
      writes brand + active canon + active targets.
- [ ] `SELECT count(*) FROM brand_canon WHERE active` = 18; embeddings non-null.
- [ ] `SELECT count(*) FROM target WHERE active` = 13; the `target_active_uniq`
      partial index holds (no duplicate active scope/metric/window).
- [ ] Re-run `seed.py` → versions bump, still exactly one active row per logical
      doc/target (idempotency check).

## Schema deltas folded in (flagged, pending live verification)
- [FIX-1] `content_item.awaiting_review_at` added (approval_seconds now references
  a real column; content_event stays authoritative).
- [FIX-2] `target_active_uniq` partial unique index (one active target per
  brand/platform-or-group/metric/window).
- [FIX-3] `content_item` CHECK: non-event kinds must carry a platform.
- [FIX-4] `target.window` → `target.window_kind` (WINDOW is a reserved word; bare
  use is a syntax risk). **This changes a column name from the original schema.**
- Added: `brand_canon.slug` + `brand_canon_active_uniq` to support versioned
  re-seeding (one active row per logical canon doc). Not in the original draft;
  needed for the seeder's upsert semantics.

> If you prefer the original column name kept and quoted (`"window"`) over the
> rename, that's a one-line change — say so and I'll switch it.

## Open confirms that touch Stream A content (not structure)
- Clinical-question boundary → the exact text of `no_go.solicitable_medical_advice`.
- v1 platform set → whether to keep IG/FB target rows in `targets.yaml`.
- Target VALUES are draft starters to ratify (structure is settled).

## Next
- Track-0 provisions Postgres → run the live acceptance block above.
- Then Stream B (crew runtime + gateway) — `gateway/litellm-config.yaml` seam is
  already stubbed; `crew/embeddings.py` can flip to the gateway provider.
