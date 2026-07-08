# Run-state — Stream F (reactive lanes & fast-lane approval)

> Append-only; must survive a context reset. Calibrated honesty: done vs pending.

## Status: BUILT & OFFLINE-VALIDATED — live run PENDING (needs A's DB + a real bot transport)

The lane router, the variation guard, the fast-lane card, and the approve/edit/kill
round-trip exist and pass a 25-check offline suite. No live DB write and no real
Telegram/Slack send have run; the policy (cap, screen, variation, freshness) is
proven against a fake ledger and the real no-go screen.

## Note on layout
Plan paths: `surfaces/fastlane-bot/` + `crew/lanes.py`. Built the bot under
`surfaces/fastlane_bot/` (underscore) for importability; `crew/lanes.py` as planned.
`crew/lanes.py` stays free of pipeline/scanner/surface imports — drafting, the
screen, and card-building are injected — so layering holds.

## Deliverables — state
- [x] `crew/lanes.py` — routes the three lanes: trend_post → own-post fast lane;
      reply → reply lane; event → digest. Enforces (in order) half-life freshness,
      reply cap, no-go screen (before AND after drafting), and variation.
- [x] `crew/variation.py` — deterministic Jaccard variation guard (`too_similar`);
      learned-embedding version can swap behind the same signature.
- [x] `surfaces/fastlane_bot/card.py` — Card model, SLA timer (`sla_remaining_minutes`),
      and the phone-ready message (`render_text`) with the original-post link.
- [x] `surfaces/fastlane_bot/bot.py` — Bot protocol; InMemoryBot (offline) +
      TelegramBot stub; `apply_card_action` round-trips approve/edit/kill.
- [x] `crew/ledger.py` — added `add_event_detail` (upsert) for the digest lane;
      reuses existing review/mark_posted/expire/reply_cap_ok.

## Verified OFFLINE (fake ledger + real no-go screen)
- [x] **reply candidate → card with original-post link + draft, within the half-life
      window** (stale items skip). (acceptance)
- [x] **approve records posted_at + content_event** (review approve → mark_posted;
      both 'approved' and 'posted' events). (acceptance)
- [x] **cap blocks the (N+1)th reply** — no draft, no card when the daily cap is hit.
      (acceptance)
- [x] **event items land in the digest with deadlines** (event_detail upserted). (acceptance)
- [x] reply lane post-screen kills a drafted reply that trips no-go (reason retained);
      variation guard kills a near-duplicate (reason low_variation); stale item expired.
- [x] trend lane cards an own-post (no reply link); SLA timer counts down and flips to
      OVERDUE; Jaccard/too_similar unit checks.
- Rendered sample: `/mnt/user-data/outputs/sample-fastlane-cards.txt`.

## PENDING — live
- [ ] Real bot transport: implement TelegramBot/SlackBot send + inline-button callbacks
      → apply_card_action, using Track-0 tokens.
- [ ] Run against A's DB: confirm review/mark_posted/expire/add_event_detail persist and
      reply_cap_ok counts real posted replies in Africa/Lagos day boundaries.
- [ ] Wire the real drafter (D's caption role via the gateway) + the real scanner
      no-go screen instance into the router (both injected today).
- [ ] SLA escalation: notify when a card crosses its deadline (ties to notify.py).

## Confirms / seams
- daily_reply_cap, sla_minutes, variation_threshold are config DRAFTS (confirm §8.4).
- Clinical-question boundary (confirm §8.2) governs what the reply drafter may say and
  what the post-screen kills — the screen is conservative until ratified.

## Next
- Stream H (optimizer, recommend-only) — needs G + a few weeks of history. Then the
  green spine is complete; Stream I (Meta DM API) stays deferred until inbound volume
  justifies it.

## UPDATE — confirms resolved (§8)
- Daily reply cap = **5**; reply SLA = **15–30 min** (target 15, limit 30). Applied to
  `LaneConfig` (daily_reply_cap=5, sla_minutes=30, sla_target_minutes=15).
- Clinical boundary = **no clinical/health advice, ever, even to redirect** — the reply
  drafter must not give health advice; the post-screen kills clinical asks. Canon updated.
- Business hours **Mon–Fri 08:00–19:00 WAT**; the reply lane only runs in-hours.
