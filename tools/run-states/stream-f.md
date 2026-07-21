# Stream F — Editor and the copy pipeline (run state)

Dispatched 2026-07-15. Working repo: `c:\Users\HP\Desktop\plural-marketing-crew`.
Built Editor's deterministic spine and proved it against the fake ledger; the finished per-platform
copy (model) and the live run are PENDING Track 0.

> **Stream-letter remap.** In the OLD plan Stream F was "reactive lanes & fast-lane approval"; in the
> NEW plan Stream F is Editor. The old run state is superseded (recoverable in git); reactive lanes
> map to the new Responder/fast-lane streams (J + the surfaces in I).

## Pre-flight (reported)

`pipeline/` already exists (old build): `caption.py` drafts finished per-platform copy through the
Stream-B gateway seam (`role='draft'`), with `strip_urls` (the X link rule at the text level) and
`enforce_limit` (per-platform character limits). Editor REUSES that for the actual copy. `crew/editor.py`
is new — the feasibility/plan/readability/backlog/revision spine. `prompts/editor.md` placed **verbatim**.

## Done (offline, verified) — `tests/test_stream_f.py` = 21 passed, 0 failed

- **`prompts/editor.md`** — verbatim.
- **`crew/editor.py`** — the spine, following the prompt + voice.md:
  - **Feasibility BEFORE drafting.** Each candidate is checked against the Stream-B gates: claim
    approved (`is_approved_claim`), product mentionable (`may_mention_product`), customer nameable for
    that product (`may_name_customer_for_product`), a dated why-now or explicit evergreen, and a
    30-day repetition check. Anything that fails is **filed to the backlog with a reason, never thrown
    away and never written around**.
  - **Plan.** One row per surviving post; every row traces to a suggestion and carries a why-now.
    Evergreen is kept a minority (never more than the dated posts; the excess is filed). Volume is cut
    to reviewer capacity when they are loaded (the overflow is filed, not force-fit).
  - **Readability by audience.** `readability_check` flags any word off the plain list — voice.md's
    never-use marketing words + the crew's own jargon (intake/sync/seam/surface) — with word-boundary
    matching (so "seam" does not fire inside "seamless"). This is the hard floor for a public caption.
  - **X link rule.** A link on X goes to the first comment unless a person approved the spend; body/bio
    otherwise.
  - **Two-round revisions.** A caption failing readability needs changes; a third failed round kills it.
  - Editor never writes canon (it proposes) and never posts — everything goes to Guardian.
- Full offline gate → ALL SUITES PASSED (Editor 21; A 67, B 33, C 23, D 15, E 18, + prior).

## §8 "done when" — status

- [x] a post naming a non-nameable customer fails before drafting — verified (feasibility → backlog,
  never reaches a row).
- [x] a public caption contains no word off the plain list — verified (readability check).
- [x] every planned row carries a suggestion id and a why now — verified.
- [x] evergreen stays a minority — verified (never exceeds dated; excess filed).

## PENDING / flagged

- **The finished per-platform copy is the model's job** (`pipeline/caption.py`, `role='draft'` through
  the gateway). Mocked/offline here; a live draft needs the gateway proxy running (Track 0).
- Reading reviewer reason codes, Analyst's approved proposals, the awareness calendar and campaign
  register (prompt "Read these before you plan") depends on those tables having live data + Track 0.
- Picture spec → Art Director is Stream H; Editor writes the spec, never picks an asset.
