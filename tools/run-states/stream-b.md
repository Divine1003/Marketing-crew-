# Stream B — Runtime and gateway (run state)

Dispatched 2026-07-15. Working repo: `c:\Users\HP\Desktop\plural-marketing-crew`.
Route every model call through LiteLLM per `decisions.md` §5; implement the gate helpers and the
ledger interface against the §7 schema; test against the fake ledger (Track 0 unprovisioned).

> Supersedes the OLD Stream B run state from the retired A–H build.

## Pre-flight (reported before building)

The gateway seam was **already built** by the prior build and is solid: `crew/model.py` routes every
call through the LiteLLM gateway (`ANTHROPIC_BASE_URL` → `/v1/messages`), resolves role→alias, clamps
capability flags, and has an injectable `MockTransport`. `run_offline.py` already asserted a call
routes through the gateway. So Stream B **extended** the runtime rather than creating it.

## Done (offline, verified) — `tests/test_stream_b.py` = 33 passed, 0 failed

- **Routing table → decisions.md §5.** `crew/config.py` now maps the agent roles onto the three
  model tiers, plus a vision tier: guardian/analyst → judge (strongest), researcher/editor/responder
  → draft (strong general), scout → scan (cheap), art_director → vision (Claude vision, same gateway).
  The tiers (judge/draft/scan) are kept so existing callers (`pipeline/caption.py` role="draft",
  the scorer role="scan") are unaffected. Verified: every role resolves to the right alias and the
  request hits the gateway endpoint.
- **Swap-alias-unchanged.** Repointing a role's alias (`local-llama`) flows through with no
  call-site change; a non-Claude alias reports `provider=other` and Claude-only features clamp away
  (extended thinking is sent for `crew-judge`, dropped for `crew-scan`). Verified.
- **Gateway config.** `gateway/litellm-config.yaml` gains `crew-vision`; refreshed `crew-draft` from
  the stale `claude-sonnet-4-6` to `claude-sonnet-5` (opus-4-8 judge, haiku-4-5 scan unchanged).
- **Gate helpers, enforced in code** (`crew/gates.py`, rewritten from the S0 spec to a real §7
  implementation). Each takes a ledger (the fake or the future Postgres ledger) + `on_date` and
  returns `Decision(allowed, reason)`, fail closed:
  - `may_mention_product` — refuses a missing/retired product, `may_mention=false`, or one under a
    future `hold_until` embargo (this is what "refuse a building product" means: NeoPharmacy, in
    build with a 2027 hold, is refused today).
  - `may_name_customer` / `may_identify_customer` / `may_name_customer_for_product` — refuse a
    missing row, `may_name=false`, a former customer, an expired relationship, a customer nameable
    in general but not for that product.
  - `may_use_asset` — usable rights = {cleared, generated}; unknown/raw/needs_release unreachable;
    a person-showing asset needs a release.
  - `is_approved_claim` — a lookup (`ledger.lookup_claim`), never similarity; only an `active` row,
    in period, of the right type, passes. Names the claim in the denial reason.
  §8 done-when verified: the helpers refuse a building product, an unnameable customer and an
  unknown-rights asset, each with a reason.
- **§7 ledger interface** (`crew/ledger_interface.py`): `LedgerRead` (the canon reads the gates use,
  incl. raw `lookup_claim`) + `LedgerWrite` (create_content_item, record_scheduled/posted,
  attach_external_post_id, add_review_feedback, sync_drive_file) + `Ledger`.
- **Single source of gate logic.** `tests/fakes/fake_ledger.py`'s convenience guards
  (`may_name`, `may_name_for_product`, `may_use_asset`, `find_approved_claim`) now DELEGATE to
  `crew/gates.py` — no duplicated policy. Stream A's 67 tests stay green through the delegation.
- Full offline gate green: run_offline 24, scanner 26, pipeline 17, surfaces 23, dashboard 26,
  lanes 25, optimizer 21, stream_a 67, stream_b 33. `run_all.py` → ALL OFFLINE SUITES PASSED.

## Flagged / deferred (not silently reconciled)

- **The real Postgres-backed ledger is PENDING Track 0.** Gates + agents are written against the
  `Ledger` interface; the only implementation today is the fake. A live DB implementation (and the
  "a call routes through the *running* proxy, verified in proxy logs" acceptance) needs Track 0's
  droplet + `litellm --config ... --port 4000`. Structurally proven; live-proven later.
- **Old `crew/ledger.py`** (old schema, 16KB) still exists and is imported by old code paths
  (`run_offline`, scanner). It is NOT the §7 ledger. Left in place; a §7 Postgres ledger replaces it
  when Track 0 lands. Recorded so nobody mistakes it for the real one.
- `crew/config.py` `BUSINESS_HOURS=(8,18)` is stale vs decisions §3 (07–22) but appears unused (scan
  hours live in `scanner/sources.yaml`, already reconciled). Left; flagged.
- Model ids in the gateway are best-effort current (opus-4-8 / sonnet-5 / haiku-4-5); re-validate
  tool-calling per model before any non-Claude swap, per the config's own note.

## §8 "done when" — status

- [x] a call routes through the proxy (endpoint + resolved alias) — verified with MockTransport.
- [x] swapping the model alias runs unchanged — verified.
- [x] helpers refuse a building product, an unnameable customer, an unknown-rights asset — verified.
- [ ] the same, observed in the *running* LiteLLM proxy's logs — PENDING Track 0.
