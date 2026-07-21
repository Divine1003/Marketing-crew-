# Stream I — The screens people use (run state)

Dispatched 2026-07-15. Working repo: `c:\Users\HP\Desktop\plural-marketing-crew`.
Built the review/fast-lane/Friday domain logic and proved it against the fake ledger; the actual
Next.js pages + live Telegram bot are PENDING Track 0.

## Pre-flight (reported)

Substantial surfaces already exist (old build): `surfaces/fastlane_bot/card.py` (SLA countdown),
`fastlane_bot/bot.py` (`apply_card_action` — one queue via the ledger), `notify.py` (pack-ready),
`pack_index/` (desktop review). Those are covered by the green `test_surfaces` / `test_lanes` and
were left untouched. Stream I adds NEW modules implementing the new §8 done-when against the §7 fake
ledger. §9 order: I precedes J because the reply lane needs the card and the approvers.

## Done (offline, verified) — `tests/test_stream_i.py` = 19 passed, 0 failed

- **`surfaces/review_screen.py`** — the four action tracks: approve the post; reject the post (a
  reason about judgement); act on one slide (accept / regenerate / reject); approve/edit/reject the
  words. Every reject writes a **scoped** reason to review_feedback (post | words | image+slide).
  Rejecting or regenerating a slide touches **that slide only** (reuses Art Director's
  `regenerate_slide`). The summary line composes itself: `Accept 1 and 2 · Regenerate 3 · Reject 4`.
  Scheduling/posting is separate (`confirm_scheduled` records a time; `confirm_posted` records a link).
- **`surfaces/approvals.py`** — the two-approver rule: a `second_approver_required` item ships only
  with a throughput approval AND a risk approval from two different people; one approval leaves it
  `awaiting_second`. An unanswered second approval past its deadline **expires and is counted**
  (`second_approval_expired`). Approving marks nothing posted.
- **`surfaces/fastlane.py`** — the card on Telegram AND the web app, one queue / one state: SLA
  countdown, original-post link, on-duty name, nudges at 10/20/30 then escalate to the second
  approver. `act(...)` from either surface mutates the SAME content_item row.
- **`surfaces/friday.py`** — the 17:30 freeze (unfinished items marked not-ready but the pack still
  ships on time — the pack never waits) and the 18:00 notification (count, not-ready, flags,
  second-approver load, and the weekend-rota message; an empty rota says so in plain words).
- Fake ledger gained `set_item_state`, `record_approval`/`approvals_for`, `bump_counter`.
- Full offline gate → ALL SUITES PASSED (screens 19; A 67, B 33, C 23, D 15, E 18, F 21, G 19, H 16, + prior).

## §8 "done when" — status

- [x] rejecting slide three regenerates slide three only.
- [x] every reject writes a scoped reason.
- [x] a second-approver item cannot ship on one approval.
- [x] an unanswered second approval expires and is counted.
- [x] approving marks nothing posted.
- [x] a pack that is not finished ships on time with the unfinished items marked not-ready.
- [x] an empty weekend rota says so in the Friday message.
- [x] editing a card in Telegram and in the web app produces the same row.

## PENDING / flagged

- **The Next.js review screen and the live Telegram bot are PENDING Track 0.** What exists is the
  domain logic both surfaces call (state lives in the ledger, so "one queue, one state" is real);
  the pages, the bot wiring (old `surfaces/telegram.py` transport is here), and the actual 17:30/18:00
  cron + emailed/Telegram delivery need Track 0 + the scheduler.
- The four HITL failure counters (nobody opened / opened-undecided / approved-never-posted /
  approved-never-applied) are Stream K's rollups; Stream I records the raw state changes they derive from.
