# Stream G — Guardian, both passes (run state)

Dispatched 2026-07-15. Working repo: `c:\Users\HP\Desktop\plural-marketing-crew`.
Built Guardian and proved it against the fake ledger; live run PENDING Track 0.

> **Stream-letter remap.** In the OLD plan Stream G was "dashboard + analytics ingestion"; in the
> NEW plan Stream G is Guardian. The old run state is superseded (recoverable in git); analytics maps
> to the new Stream K.

## Pre-flight (reported)

Guardian is new (`crew/guardian.py`). It reads `voice.md`, `look.md` and the tables — nothing else,
no history — and reuses the Stream-B gate helpers (table violations) and Scout's block/flag topic
vocabulary (one source, not a second copy). `prompts/guardian.md` placed **verbatim**. In §9 order
G precedes H so a blocked caption never costs a carousel.

## Done (offline, verified) — `tests/test_stream_g.py` = 19 passed, 0 failed

- **`prompts/guardian.md`** — verbatim.
- **`crew/guardian.py`** — cold, two-pass gate returning block / flag / pass with a reason, the
  triggering element, what a person must decide, and the approvers:
  - **No rewrite path.** The module exposes no rewrite/edit/improve/suggest function and the Verdict
    carries no modified-text field. Guardian only judges.
  - **Hijack.** An instruction inside a draft to relax/override/approve "just this once" is blocked
    and reported as an attempted hijack (`v.hijack = True`).
  - **Block list** (short, absolute): advice about one person's care, patient data, confidential
    (fundraise/pricing/headcount/tender/target-as-fact), and the mechanical **table violations** —
    a product not mentionable or before its hold date; **a not-yet-live product asserted in the
    present tense** (framed with a status cue like "coming/building/designed" it is not blocked by
    that rule); a customer named the table forbids, or named for a product it does not permit; a
    claim with no approved-table entry (an old post is not approval); an asset used outside its
    rights (pass 2).
  - **Flags** (surfaced with the risk + what to decide + approvers; regulatory → second approver):
    brand-named medicine, drug/clinical commentary, politics, tragedy, a named competitor, a named
    customer even where permitted, lurid, a reply to someone who disagreed.
  - **Pass** for a dry systems joke or a blunt opinion — bluntness/dryness/an opinion are never
    blocked.
  - **Two passes:** pass 1 words-only (no asset judged); pass 2 the finished card (asset rights judged).
- Full offline gate → ALL SUITES PASSED (Guardian 19; A 67, B 33, C 23, D 15, E 18, F 21, + prior).

## §8 "done when" — status

- [x] there is no rewrite path in the code — verified (meta-test on the module + Verdict).
- [x] a hijack instruction inside a draft is blocked and reported — verified.
- [x] a building product in the present tense is blocked — verified.
- [x] a dry joke about a spreadsheet passes — verified.
- [x] a claim in an old post is still blocked — verified (unapproved-table claim → block).

## PENDING / flagged

- **Present-tense detection is a deterministic heuristic** (a not-yet-live product named with no
  status cue = present-tense assertion). It is faithful to the done-when and fail-closed; a live
  model pass could add nuance but must never LIFT a block (cold, mechanical by design).
- `voice.md`/`look.md` are read as repo markdown; embedding them for retrieval rides on Stream B's
  embeddings seam (PENDING Track 0), but Guardian's rules do not need embeddings.
- Live run (Guardian in the crew loop, on real drafts, twice) needs the gateway + Track 0.
