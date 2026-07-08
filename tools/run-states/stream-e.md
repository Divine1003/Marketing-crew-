# Run-state — Stream E (Floor-1 publishing loop)

> Append-only; must survive a context reset. Calibrated honesty: done vs pending.

## Status: BUILT & OFFLINE-VALIDATED — live run PENDING (needs A's DB + a real notifier)

The staging runbook, the decision round-trip, and the pack-ready ping exist and
pass a 23-check offline suite. No live DB write and no real Slack/Telegram send
have been exercised; the round-trip is proven against a fake ledger that mirrors
the real transition contracts.

## Note on layout
Plan path was `surfaces/pack-index/`; built as `surfaces/pack_index/` (underscore)
so it imports as a Python module. Same intent, importable name.

## Deliverables — state
- [x] `surfaces/pack_index/build.py` — renders the pack into `runbook.html` (the
      Floor-1 surface the human schedules/posts from) + `runbook-index.json`.
      Per row: copy-ready caption, spec-sized media filename, explicit link-
      placement instruction (first comment / bio / body), status pill. Styled with
      the dashboard's design tokens so it's coherent with the ops console.
- [x] `surfaces/pack_index/review.py` — `submit_pack_for_review()` (drafted →
      awaiting_review, starts the SLA clock) and `apply_decision()` mapping a
      surface verdict to the ledger transition (approve/edit/kill/schedule/posted).
- [x] `surfaces/notify.py` — Friday "pack ready" ping; pluggable Notifier
      (ConsoleNotifier offline default; Slack/Telegram/email stubs).
- [x] `pipeline/pack.py` — IndexRow gained `link_url` so the runbook can show the
      exact link to place (small additive change to Stream D; D suite still green).

## Drives existing ledger transitions (no new plumbing)
submit_for_review · review(approve|edit|kill, kill_reason, approval_seconds) ·
schedule(scheduled_for) · mark_posted — all already in `crew/ledger.py` from B.

## Verified OFFLINE (fake ledger + temp dirs)
- [x] submit moves every draft to awaiting_review with an event logged.
- [x] **approve/kill write a content_event + update status.** (acceptance)
- [x] **killed rows retain the reason; kill refused without one.** (acceptance)
- [x] **scheduled rows carry scheduled_for; schedule refused without it.** (acceptance)
- [x] runbook: one card per row, scheduling order, per-platform link instruction,
      summary counts, machine index emitted.
- [x] pack-ready ping carries awaiting-review count, SLA, runbook link.
- Rendered sample: `/mnt/user-data/outputs/sample-runbook/runbook.html` (4 items).

## PENDING — live
- [ ] Run the round-trip against A's DB: confirm content_event rows + status/
      kill_reason/scheduled_for/approval_seconds persist as the SQL intends.
- [ ] Real notifier: wire ConsoleNotifier → Slack/Telegram webhook (Track-0 token).
- [ ] Host the runbook where ops can open it (the static page is generated; serving
      + the approve/kill buttons posting back to review.py is the Stream-G console).
- [ ] Friday cron to assemble pack (D) → submit_for_review → build runbook → ping.

## Confirms / seams
- SLA deadline + quiet-hours are display-only here (open confirm §8.4); the value
  flows in via PackSummary.review_by once ratified.
- The runbook's buttons are inert in v1 (Floor-1 is read+manual); F's fast-lane bot
  and G's console are where decisions get an interactive backend.

## Next
- Per dispatch order: Stream G (dashboard + analytics ingestion) — reads the ledger
  this stream writes to; then Stream F (reactive lanes + mobile fast-lane card),
  which needs C and E.

## UPDATE — confirms resolved (§8)
- SLA numbers settled: fast-lane reply **15–30 min**; pack-review SLA flows via
  PackSummary.review_by. Business hours **Mon–Fri 08:00–19:00 WAT**.
