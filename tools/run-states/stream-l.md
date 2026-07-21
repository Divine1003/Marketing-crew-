# Stream L — Analyst (run state)

Dispatched 2026-07-16. Working repo: `c:\Users\HP\Desktop\plural-marketing-crew`.
Built the Analyst's two-pass measure/propose and proved it against the fake ledger. This is the last
build stream (A–L); Stream M (DM API) is deferred per the plan.

## Pre-flight (reported)

`optimizer/` (propose/apply/objective/report, with an off-limits guard) exists and is green in
`test_optimizer` — left untouched; it maps to this stream in the old lettering. `crew/analyst.py` is
new and reads Stream K's rollups/counters (`dashboard/analytics.py`). `prompts/analyst.md` placed
**verbatim**. §9 order: L is last, after K (needs a few weeks of history in practice).

## Done (offline, verified) — `tests/test_stream_l.py` = 16 passed, 0 failed

- **`prompts/analyst.md`** — verbatim.
- **`crew/analyst.py`** — two passes that never merge:
  - **Pass one, `measure` → `save_report`.** Scoreboard split by audience (from K, never blended);
    kill rate by reason with each reason mapped to the agent/table it implicates (analyst.md table);
    the four HITL counters; research adoption + blocked backlog; guardrail (unfollow / negative
    sentiment) breach flag. It never invents a number.
  - **Pass two, `propose` — enforced to run only after the report is SAVED** (`propose` raises on an
    unsaved report). Validation gates: **no proposal without a cited row**; each is a falsifiable
    hypothesis (metric + audience + falsifier); at most three; only the allowed levers (topic /
    format / pillar-mix / audience-mix / timing / hook / cadence / source-weights); locked levers
    refused (block/flag lists, reply cap, approvers, second-approver, budget, gate, human review,
    targets, tables); **a proposal that reduces opinions on cost grounds is rejected** — the voice is
    not optimised away. **A guardrail breach drops every growth proposal — only a correction survives.**
  - It proposes; a person decides; nothing here applies/publishes/schedules/spends.
- Full offline gate → **ALL SUITES PASSED** (Analyst 16; A 67, B 33, C 23, D 15, E 18, F 21, G 19,
  H 16, I 19, J 14, K 14, + the seven prior suites).

## §8 "done when" — status

- [x] pass two cannot run before pass one is saved — enforced (`propose` raises), not merely intended.
- [x] no proposal without a cited row — verified.
- [x] a guardrail breach stops every growth proposal — verified.
- [x] no proposal reduces the share of opinions on grounds of cost — verified.

## PENDING / flagged

- **Approval-cost / waiting-time metrics** (engagement per unit approval effort, approval latency by
  lane/approver, revision rounds) are computed from `content_event`/timestamps — Stream I records the
  raw state changes; wiring the full derivation needs live data + Track 0's DB. The objective and the
  proposal gates are proven; the richest people-metrics fill in once the loop runs.
- Writing a lesson to long-term memory happens only after a person applied a proposal and a result
  landed (never on one week, never on the agent's own inference) — that path waits for live runs.
- `optimizer/` (old build) overlaps conceptually; a later cleanup can fold it into `crew/analyst.py`
  or retire it. Left in place, green, flagged.
