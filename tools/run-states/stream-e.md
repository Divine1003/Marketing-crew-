# Stream E — Researcher (run state)

Dispatched 2026-07-15 (parallel with D). Working repo: `c:\Users\HP\Desktop\plural-marketing-crew`.
Built Researcher's deterministic spine and proved it against the fake ledger; retrieval + DB PENDING Track 0.

> **Stream-letter remap.** In the OLD plan Stream E was "Floor-1 publishing loop"; in the NEW plan
> Stream E is Researcher. The old run state is superseded (recoverable in git); that work maps to the
> new publishing/console surfaces (Stream I).

## Pre-flight (reported)

`crew/researcher.py` is new. `prompts/researcher.md` placed **verbatim**. Note the OLD
`prompts/research.system.md` is the retired pilot's research prompt — different, orphaned (pilot
retired), left in place and flagged; not the new Researcher.

## Done (offline, verified) — `tests/test_stream_e.py` = 18 passed, 0 failed

- **`prompts/researcher.md`** — verbatim.
- **`crew/researcher.py`** — the deterministic spine that makes the model's output safe and checkable:
  - **Validation:** every suggestion carries a source, a pillar (one of five) and an audience
    (trade/public), a dated why-now or an explicit evergreen mark, and — for a point of view — a
    bandwagon answer. Invalid suggestions are rejected, not recorded as proposed.
  - **Claim gap → proposal.** A suggestion needing an unapproved claim raises a `canon_proposal`
    (target approved_claim) and is marked `blocked_needs_claim`; it does NOT write around the gap and
    never writes the claim itself. An already-approved claim lets the suggestion proceed.
  - **Table guards.** It refuses to suggest naming a customer the table forbids or mentioning a
    product the table forbids (reads the gates from Stream B).
  - **Disagreements named, not settled.** The `Disagreement` type carries both positions + both
    sources and deliberately has no resolution field; the brief prints both sides marked "not settled".
  - Writes `research_brief` + `suggestion` rows. **Never writes canon — it proposes; a human approves.**
- Full offline gate → ALL SUITES PASSED.

## §8 "done when" — status

- [x] every suggestion has a source and a pillar and an audience — verified (validation).
- [x] a suggestion needing an unapproved claim produces a proposal rather than a workaround — verified.
- [x] conflicting sources are named, not settled — verified.

## PENDING / flagged

- **Retrieval** (the four questions across the five source families — competitors, adjacent
  fintech, regulators/filings, demand signals) is the model + network layer, not built here. The
  spine that validates and de-risks the model's output is what's proven.
- Reading Responder's reply log, Scout's parked research leads, 90-day performance and reason codes
  (prompt "Read these before you start") depends on those tables having live data — PENDING the
  agents that fill them + Track 0's DB.
- `prompts/research.system.md` (old pilot) is orphaned; leave or delete in a later cleanup.
