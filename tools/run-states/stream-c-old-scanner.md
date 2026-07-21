# Run-state — Stream C (scanning & scoring)

> Append-only; must survive a context reset. Calibrated honesty: done vs pending.

## Status: BUILT & OFFLINE-VALIDATED — live run PENDING (needs A's DB + real fetchers)

Scanner pipeline exists and passes a 25-check offline suite with a fake ledger and
fixtures. No live fetch (RSS/scrape/read-API) and no DB write have been exercised.

## Deliverables — state
- [x] `scanner/sources.yaml` — four buckets (brand/competitor, health news, trends,
      events), the read/write line encoded (RSS/scrape/cheap read API; never the X
      firehose), competitors + primary_platform + business-hours config.
- [x] `scanner/no_go_rules.yaml` + `scanner/no_go.py` — DETERMINISTIC screen keyed
      to canon no_go slugs; competitor rule needs name+dispute cue. Runs first.
- [x] `scanner/rubrics/{trend,reply_candidate,event}.yaml` + `scanner/score.py` —
      per-type weighted scoring; misinformation never surfaces (flag-only).
- [x] `scanner/classify.py` — bucket+cues → source_kind/opportunity/kind/lane/platform.
- [x] `scanner/fetch.py` — FixtureFetcher (offline), stdlib RSSFetcher, scrape/
      read-API stubs (network-bound, documented).
- [x] `scanner/scan.py` — orchestrator (no-go-first), business-hours gate, scan_item
      + surfaced content_item writes; ledger injected.

## Verified OFFLINE (fake ledger + fixtures)
- [x] no-go screen kills medical-advice/politics/competitor-dispute; passes clean +
      competitor-without-dispute. **Acceptance: no-go hits recorded, never surfaced.**
- [x] full pass over 8 fixtures: 8 scan_item logged, 2 no-go (not surfaced, no
      content_item), 3 surfaced (reply/trend_post/event), 3 logged-only
      (low-relevance/research/misinformation). **Acceptance: ≥N scan rows; surfaced
      rows carry relevance/risk/half_life; reply has platform+target_post_url; event
      has null platform (CHECK-safe).**
- [x] business-hours gate true for Tue 10:00 WAT, false for Saturday and 22:00.

## PENDING — live
- [ ] Real fetchers: wire RSSFetcher to the health-news feeds; implement the
      scrape (headed-Playwright) + cheap X read-API providers in sources.yaml.
- [ ] Run against A's DB: confirm scan_item + content_item rows persist and
      origin_scan_id links surfaced items to their scan row.
- [ ] Cron: install the Lagos-business-hours schedule (e.g. `0 8-17 * * 1-5` in WAT)
      calling `python scanner/scan.py` (which self-gates via is_business_hours).

## Tuning / confirms
- no_go patterns are conservative DRAFTS — ratify with the clinical-question confirm
  (the screen currently kills individualised-clinical asks outright).
- rubric thresholds/weights and base-risk floors are starting values to calibrate
  on real volume (reply base risk lowered 0.40→0.25 so clean replies can surface).

## Next
- Stream E (Floor-1 publishing surfaces) consumes surfaced content_items;
  Stream F (reactive lanes/fast-lane) routes them and adds the SLA/cap/approval card.

## UPDATE — confirms resolved (§8)
- Clinical boundary settled: **no clinical/health advice** — the no-go screen kills
  clinical/health-advice asks outright (no redirect). canon/no_go.md updated.
- Business hours now **[8, 19]** (08:00–19:00 WAT), Mon–Fri, in sources.yaml.
- Platform set = all four; scan sources stay LinkedIn/X for mentions (IG/FB are publish
  surfaces, thin public read); revisit if IG/FB mention-scanning is wanted.
