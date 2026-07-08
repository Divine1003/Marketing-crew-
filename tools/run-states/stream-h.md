# Run-state — Stream H (optimizer, recommend-only)

> Append-only; must survive a context reset. Calibrated honesty: done vs pending.

## Status: BUILT & OFFLINE-VALIDATED — live run PENDING (needs G's rollups + weeks of history)

The objective, the proposal engine, the apply step, and the weekly artifact exist
and pass a 21-check offline suite against synthetic scoreboards. No live run: the
optimizer's real dependency is a few weeks of metric_rollup + HITL history, which
only exists once the system has been posting for a while.

## Deliverables — state
- [x] `optimizer/objective.py` — engagement PER UNIT of approval effort; effort rises
      with avg approval latency, kill rate, edit rate. The optimizer maximizes this
      ratio, never raw engagement (avoids a kill-rate spiral).
- [x] `optimizer/propose.py` — weekly scoreboard-vs-target → small set of bounded
      hypotheses on topic/format/time/hook/cadence-in-range. Each cites its metric.
      Guardrail breach suppresses GROWTH proposals (stabilize first). Off-limits
      (no-go list, reply cap, budget) refused by construction + a text guard.
- [x] `optimizer/apply.py` — folds an APPROVED proposal into next week's drafting
      strategy config (version bump + audit trail). Pure; off-limits refused.
- [x] `optimizer/report.py` — weekly artifact: proposals.md (human) + proposals.json
      (tooling), with the objective score and the recommend-only banner.

## Verified OFFLINE (synthetic scoreboards + HITL)
- [x] **proposals cite the metric they target** (target_metric + evidence string). (acceptance)
- [x] **change-count capped** at max_proposals (few-at-a-time). (acceptance)
- [x] **guardrail breach suppresses growth proposals**; a stabilize proposal targets the
      breached guardrail. (acceptance)
- [x] **nothing auto-applies** — every proposal is status 'proposed'; apply is a separate
      explicit, audited call. (acceptance)
- [x] objective penalizes kills/latency (same engagement → lower score as effort rises).
- [x] HITL-driven quality proposal when kill rate / latency is high (objective in action).
- [x] off-limits guard catches lever names and hypotheses mentioning reply cap / no-go /
      budget; apply refuses off-limits levers.
- Rendered sample: `/mnt/user-data/outputs/sample-proposals/proposals.md`.

## PENDING — live
- [ ] Feed real history: G's `metric_rollup` (multi-week) + `hitl_health` over time;
      the proposal quality is only as good as the trend data behind it.
- [ ] Weekly cron (Sun, Lagos TZ): build scoreboard → propose → write the artifact →
      ping the human (notify.py). Human approves → apply_proposal → save strategy.
- [ ] Wire the strategy config into the drafter (D/F) so approved levers actually shape
      next week's drafts (the config is written; the read-side hook is the live work).
- [ ] Calibrate lever map + thresholds (kill_rate 0.20, latency 1800s, max 3) on real data.

## Guardrails honored (locked decision)
- Recommend-only; bounded action space; objective = engagement per approval effort.
- CANNOT touch the no-go list, reply cap, or budget — enforced in propose() and apply().

## Next
- Green spine is now complete (Track-0 + A–H built & offline-validated). Remaining work
  is LIVE bring-up (DB, gateway, fetchers, analytics, bot) per each run-state's pending
  block, plus the §8 confirms. Stream I (Meta DM API) stays deferred until inbound
  volume justifies it.

## UPDATE — confirms resolved (§8)
- §8 confirms are ratified (platform set = all four; NO clinical/health advice even to
  redirect; analytics = native export; reply SLA 15–30 min; daily cap 5; hours Mon–Fri
  08:00–19:00 WAT). See canon/locked_decisions.md.
- Still DRAFT (not part of §8): the specific target VALUES in canon/targets.yaml (reach
  40000, engagement_rate 0.04, etc.) and model-routing thresholds — ratify on real data.
  The optimizer already reads whatever targets are seeded, so no code change is needed
  when those numbers are finalized.
