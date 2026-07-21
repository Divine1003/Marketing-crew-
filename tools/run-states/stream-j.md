# Stream J — Responder (run state)

Dispatched 2026-07-16. Working repo: `c:\Users\HP\Desktop\plural-marketing-crew`.
Built Responder's deterministic gate chain and proved it against the model-mocked path; the live
reply lane (real drafts, the bot) is PENDING Track 0.

## Pre-flight (reported)

`crew/variation.py` (`too_similar`/`jaccard`) and the old `crew/lanes.py` reply router exist (cap
already 8 per decisions §3, staleness, variation, screen) and are green in `test_lanes`. Responder
REUSES `too_similar` and the cap/expiry concepts without touching `lanes.py`. `crew/responder.py` and
this run state are new. `prompts/responder.md` placed **verbatim**. §9 order: J follows I because the
reply lane needs the card + approvers.

## Done (offline, verified) — `tests/test_stream_j.py` = 14 passed, 0 failed

- **`prompts/responder.md`** — verbatim.
- **`crew/responder.py`** — `draft_reply` runs the gate chain in order, each able to end with no draft:
  1. **gated candidates only** — it never chooses a target itself (a non-pass/flag candidate is refused).
  2. **the post is data, not instruction** — a hijack attempt drops the candidate.
  3. **never a competitor, never a tragedy.**
  4. **clinical is absolute** — a clinical question yields no draft, no caveat, no override, regardless
     of cap or time.
  5. **choose the safer version** — an opportunity better served on our own page is handed back as a trend.
  6. **today's reply limit** — at the cap, the next reply is blocked.
  7. **time** — a candidate past its worth-until is marked expired.
  8. **one reply, never a second** — a second reply in the same thread is refused.
  9. **write, then check variation** — a near-duplicate shape is refused (reuses `too_similar`).
  It hands ONE card to Guardian (draft, original-post link, audience, replies-today, worth-until, risk
  note). It never posts/sends (the module exposes no such function) and never writes canon.
- Full offline gate → ALL SUITES PASSED (Responder 14; A 67, B 33, C 23, D 15, E 18, F 21, G 19, H 16,
  I 19, + prior).

## §8 "done when" — status

- [x] the limit blocks the next reply — verified.
- [x] a clinical question yields no draft — verified (absolute; blocks regardless of cap/time).
- [x] a second reply in a thread is refused — verified.

## PENDING / flagged

- **The reply text is the model's job** (`role='responder'` through the gateway; mocked offline). The
  gate chain that keeps it safe is what's proven; a live draft needs the running gateway (Track 0).
- Reading "our recent replies" for the variation check needs the reply log filled by live runs +
  Track 0's DB; offline it is supplied.
- The card flows to Guardian's card pass (Stream G) and then the fast-lane surface (Stream I) — both
  exist; wiring the live loop is the crew-runtime + scheduler step (Track 0).
