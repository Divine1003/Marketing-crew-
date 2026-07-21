# db/CONTRACT.md — the ledger contract (Stream A, plan §7)

One page. Authoritative schema: `db/migrations/0001_init.sql`. Build against no database via
`tests/fakes/ledger.py` + `tests/fixtures/fixtures.py`.

## The two rules the database enforces

1. **Agents propose, only an admin writes canon.** `crew_agent` has `SELECT` on the canon tables
   and no write (granted, then explicitly revoked). Canon: `product`, `customer`,
   `customer_consent`, `customer_product`, `approved_claim`, `target`, `campaign`,
   `calendar_event`, `approver`, `rota`. Agents read/write the ledger and INSERT proposals:
   `content_item`, `content_media`, `review_feedback`, `suggestion`, `research_brief`, `asset`,
   `lead`, `proposal`, `canon_proposal`.
2. **Fail closed.** `product.may_mention` and `customer.may_name` default false. `asset.rights`
   defaults `unknown` (unreachable). Seeded `approved_claim` rows are `active=false` (proposals,
   not approvals). Every gate says no on a missing/unknown row.

## The things easy to get wrong (enforced or defaulted in SQL)

- **Status ≠ permission.** `product.status` (designed/building/live/retired) is a different column
  from `product.may_mention`. A live product we still may not mention is a real state.
- **Naming is a master gate; describing-without-naming is its own gate.** `customer.may_name` and
  `customer.may_describe_unnamed`, plus per-scope `customer_consent` (name|logo|quote|numbers).
  Per-product nameability is `customer_product.may_name_this`. A `former` customer or one past
  `until` is never named.
- **`asset.rights` from the Drive folder.** `db/drive_rights.py` maps cleared→cleared,
  needs-release→needs_release, raw→raw, everything else→unknown. Usable rights = {cleared,
  generated}; a person-showing asset needs `release_on_file`.
- **`approved_claim` is a lookup, never a similarity search.** Only `active=true` rows in period
  count. No embedding column.
- **`target.audience` NOT NULL.** Targets never blend trade and public.
- **Scheduled XOR posted.** `content_item` CHECK forbids both `scheduled_for` and `posted_url`.

## content_item (the spine)

§7's ~24 columns: audience, pillar, suggestion_id, product_id, customer_id, campaign_id, why_now,
expires_at, evergreen, gate_state, risk_note, risk_class, approver_handle, second_approver_handle,
second_approver_required, opened_at, state, scheduled_for, posted_url, external_post_id, posted_at,
link_pending, resolve_attempts, revision_count. Plus base columns (id, kind, platform, copy,
hashtags, link_placement, timestamps) marked `[base]` in the migration.

## Decisions where §7 was silent (recorded, not silently chosen — see run-states/stream-a.md)

- No pre-existing ledger: content_item/content_media/target built fresh, with `[base]` columns.
- Tables §7 omits are deferred to their streams, **not** created here: `scan_item` (D),
  `content_event`/audit, `performance_snapshot` + `metric_rollup` (K), `learned_memory`.
  `proposal.rollup_id` is a bare uuid until Stream K adds rollups.
- `asset.rights` is `text` (not an enum) because §7 defines no rights enum; allowed values are
  documented in `db/drive_rights.py`.
- The S0-era `crew/gates.py` and `crew/ledger_interface.py` remain but describe the S0 schema; they
  are Stream B's to reconcile (Stream B owns "gate helpers enforced in code").

## Build against no database

`FakeLedger` (tests/fakes) loads the §7 fixtures, maps Drive folders to rights, seeds claims from
`canon/approved_claims.md` (all `active=false`), and enforces schedule-XOR-post. `tests/test_stream_a.py`
is the offline acceptance. Live-DB items (apply migration, crew_agent write refusal, corpus search)
are PENDING Track 0.
