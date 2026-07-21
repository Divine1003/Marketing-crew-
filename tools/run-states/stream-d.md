# Stream D — Scout (run state)

Dispatched 2026-07-15 (parallel with E). Working repo: `c:\Users\HP\Desktop\plural-marketing-crew`.
Built Scout's deterministic spine and proved it against the fake ledger; live fetch + DB PENDING Track 0.

> **Stream-letter remap.** In the OLD plan Stream D was "content pipeline"; in the NEW plan Stream D
> is Scout. The old content-pipeline run state is superseded (recoverable in git); that work maps to
> the new Editor/pipeline streams (F+).

## Pre-flight (reported)

The scanner already exists (`scanner/`: no_go screen, classify, score) and is green — it is Scout's
collection/scoring tool, not Scout. Scout LAYERS the new three-state gate + labelling + bandwagon on
top. `crew/scout.py` is new. `prompts/scout.md` placed **verbatim** (no additions/removals).

## Done (offline, verified) — `tests/test_stream_d.py` = 15 passed, 0 failed

- **`prompts/scout.md`** — verbatim.
- **`crew/scout.py`** — deterministic gate → sort → bandwagon → surface, following the prompt:
  - **Three-state gate.** Reconciliation: under the new plan most old no-go *kills* become **flags**.
    Only advice about one person's care is a hard BLOCK; confidential material and identifiable-patient
    data are the other blocks. Drug/treatment claims, NAFDAC/PCN-adjacent advertising, politics,
    tragedy, a named competitor/customer, and a brand-named medicine all FLAG (with the risk written
    on them; regulatory ones mark `second_approver_required`). **This is where the NAFDAC/PCN rule
    from the retired `no_go.md` now lives** (mapped from `no_go.nafdac_pcn_advertising_rules`).
  - **Brand vs ingredient:** a medicine named by brand (Ozempic) flags; the active ingredient alone
    (semaglutide) does not.
  - **Sort:** trend / reply / event / research_lead / nothing. A **research lead is parked** —
    logged, never surfaced, never pings a person.
  - **Bandwagon:** a point of view with no "what do we know that the timeline does not" answer never
    surfaces (drop_reason below_bar).
  - **Worth-acting-until** from the table (breaking 4h / hashtag 24h / policy 7d / evergreen none).
  - Writes `scan_item` (records the rule on a block) and surfaces `content_item` candidates. **Never
    writes canon, never writes anything postable.**
- **Migration `0002_scout.sql`** — adds the `scan_item` table §7 deferred to Scout (gate_state +
  drop_reason + no_go_hit + the block-needs-reason CHECK), plus `content_item.origin_scan_id`.
- Fake ledger gained `log_scan_item`. Full offline gate → ALL SUITES PASSED.

## §8 "done when" — status

- [x] a blocked item never surfaces and records its rule — verified (scan_item logs the rule).
- [x] a trending drug topic surfaces as a flag with a risk note — verified.
- [x] a brand name flags and an active ingredient does not — verified.
- [x] a point of view with no bandwagon answer never surfaces — verified.
- [x] research leads never ping a person — verified (parked).

## PENDING / flagged

- **Live collection** (RSS/scrape/cheap read APIs, robots.txt + rate limits) is not built — needs
  network + Track 0. Scout's gate/sort/label/bandwagon logic is proven on supplied items.
- The **LLM-scored nuance** (author mood, reach, opening type) and the tiered clock (07:00–22:00,
  weekends) are the model + scheduler layer; the deterministic gate + bandwagon are what's tested.
- `0002_scout.sql` verified structurally; applying it to a live Postgres is PENDING Track 0.
