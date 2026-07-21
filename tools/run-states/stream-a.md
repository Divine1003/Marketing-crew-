# Stream A — Database, canon, corpus, Drive sync (run state)

Dispatched 2026-07-15. Working repo: `c:\Users\HP\Desktop\plural-marketing-crew`.
Reconciliation resolved in the dispatch (no re-asking): rewrite the schema to plan §7 in place,
no existing ledger, seed claims into the table, retire superseded canon, build/test against the
fake ledger (Track 0 unprovisioned).

> This supersedes the OLD Stream A run state from the retired A–H build.

## Done (offline, verified) — `tests/test_stream_a.py` = 67 passed, 0 failed

- **Schema → plan §7, exact.** `db/migrations/0001_init.sql` rewritten in place (S0 version
  recoverable in git). All 10 §7 enums; all §7 tables (product, customer, customer_consent as
  per-scope grants, customer_product, approved_claim, asset, campaign, calendar_event, approver,
  canon_proposal, research_brief, suggestion, review_feedback, lead, rota, proposal); content_item
  with all ~24 §7 columns; content_media with alt_text + slide_index; target with `audience NOT NULL`.
  Roles `crew_admin`/`crew_agent` with canon writes granted-then-revoked. Idempotent by construction.
- **Drive folder → rights.** `db/drive_rights.py`: cleared/needs-release/raw map to rights;
  anything outside a known folder → `unknown` → unreachable. `asset_reachable` also blocks a
  person-showing asset without a release.
- **Claim seeding.** `db/seed_claims.py` parses `canon/approved_claims.md` (PC→platform, WC→world;
  CC customer-claims returned separately, not silently dropped). **Every seeded row lands
  `active=false`** — the file says nothing is approved yet, and agents propose / admins approve.
  Guardian therefore blocks every claim until a human flips `active` in the console. Fail closed.
- **Fake ledger + fixtures → §7.** `tests/fakes/ledger.py` + `tests/fixtures/fixtures.py` reshaped:
  the hard cases (mentionable/unmentionable/building/designed products; nameable / undescribable /
  describable-not-nameable / two-product / former customers; cleared/unknown/generated/person-no-
  release assets; active/pending/expired/nonexistent claims). "A customer with may_name false cannot
  be named by any code path" is demonstrated by the fail-closed `may_name`/`may_name_for_product`
  guards (the behaviour Stream B's gates.py will enforce on the real DB).
- **Superseded canon retired** (reported first, then removed; git-recoverable):
  - `canon/locked_decisions.md` — the OLD plan's §1; directly contradicts the new canon (reply cap
    5 vs 8, SLA 15–30 vs 30, Mon–Fri 08–19 weekends-idle vs 07–22 weekends-included, a `brand_id`
    multi-brand seam the single-brand plan drops). Only reader was the old seed→brand_canon path
    (dropped by §7).
  - `canon/no_go.md` — its runtime gate is `scanner/no_go_rules.yaml` (untouched); its policy is now
    plan §2 (Block/Flag lists) + `decisions.md` §2. **Preserve:** its NAFDAC/PCN advertising-rules
    detail is NOT captured in the new prose canon — Stream D/G must encode it into Guardian's rules /
    the claims table. Recorded here so it is not lost.
- Full offline gate green: run_offline 24, scanner 26, pipeline 17, surfaces 23, dashboard 26,
  lanes 25, optimizer 21, stream_a 67. `test_contract` (S0) replaced by `test_stream_a` in run_all.

## Non-silent departures from a literal §7 (so nobody re-derives them differently)

- **[base] columns/enums** content_item/content_media/target need but §7 does not name (id,
  timestamps, kind, platform, copy, hashtags, link_placement; enums platform/item_kind/link_placement).
  Tagged `[base]` in the migration.
- **§7 OMITS tables later streams need** — NOT created here, deferred to their streams:
  `scan_item` (Stream D / Scout), an audit `content_event` (state-change log), `performance_snapshot`
  + `metric_rollup` (Stream K), `learned_memory`. `proposal.rollup_id` is a bare uuid until K.
- **`asset.rights` is `text`** (not an enum) because §7 defines no rights enum; allowed values live
  in `db/drive_rights.py`.
- **S0 leftovers `crew/gates.py` + `crew/ledger_interface.py`** describe the S0 schema and are now
  orphaned (nothing imports them). Left in place for **Stream B** to reconcile (B owns "gate helpers
  enforced in code"). Flagged, not silently reconciled.

## PENDING — needs Track 0 / later streams (not blockers, per dispatch)

- Apply `0001_init.sql` to a live Postgres; verify `crew_agent` INSERT into a canon table raises;
  verify re-apply is a no-op. Needs the managed Postgres from Track 0.
- **Corpus scrape + embed → "the corpus is searchable."** Needs a network scrape + an embeddings
  provider (Track 0) and the embeddings helper (Stream B). `research_brief.embedding` + hnsw index
  exist; the ingestion is not built. Deferred, reported — not silently skipped.
- Load voice.md/look.md for retrieval: they stay as repo markdown (§3); embedding them for agent
  retrieval rides on the same embeddings seam as the corpus (Stream B).

## Stream A "done when" — status

- [x] a Drive file outside a known folder lands with unknown rights and is unreachable — verified offline.
- [x] a customer with may_name false cannot be named by any code path — fail-closed guards +
  `may_name` DEFAULT false + role grant; gate functions land in Stream B.
- [ ] the corpus is searchable — PENDING (needs embeddings provider + scrape).
- [ ] migration applies + re-applies cleanly on a live DB — PENDING Track 0 (verified structurally).
