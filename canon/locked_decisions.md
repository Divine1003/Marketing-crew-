---
doc_type: locked_decision
split: heading
---

# Plural Health crew — locked decisions

Inherited by every dispatch. Do not relitigate inside a stream; changes happen
here, version-bumped, and re-seeded. Mirrors §1 of the implementation plan.

## Brand scope

Plural Health only. The `brand_id` seam is present everywhere; adding Apex later
is an INSERT plus per-brand canon/targets, not a migration.

## Publishing — Floor 1

Agent drafts; a human posts/schedules manually via each platform's native
composer. No publishing APIs in v1. The agent's job is to make the human's step
collapse to review + schedule.

## Reactive engine — full fast lane

Committed: trend-own-posts + reply lane + event digest, with dedicated human(s)
on the fast lane. To be tested, not cut from v1.

## Reply lane discipline

Human posts replies manually. A daily cap on outbound brand replies is enforced
in app logic (**5/day**, confirm §8.4). Variation is enforced so replies never
read as templated. The no-go screen runs BEFORE drafting (and again on the
draft). Fast-lane reply SLA is **15–30 min** (target 15, hard limit 30). The
brand gives **no clinical or health advice** in replies — see the no-go list.

## v1 operating parameters (resolved confirms §8)

Ratified — treat as locked, version-bump to change:

- **Platform set:** ALL FOUR — LinkedIn, X, Instagram, Facebook (§8.1). All four are
  publish + target platforms (pipeline drafts/sizes for each). Reactive mention/reply
  scanning covers the readable public surfaces — X + LinkedIn — in v1; Instagram and
  Facebook are publish-only (no public mention search without paid access). Confirmed
  fine for v1.
- **Clinical boundary:** NO clinical/health advice, ever, even to redirect;
  operational/product questions still allowed (§8.2).
- **Analytics ingestion:** native per-post export (CSV the human downloads); no
  analytics API in v1 (§8.3).
- **Reply SLA:** 15–30 min (target 15, limit 30) (§8.4).
- **Daily reply cap:** 5 (§8.4).
- **Business hours:** Africa/Lagos, Mon–Fri, 08:00–19:00 WAT (§8.4). End is exclusive:
  the last scan fires in the 18:00 (6pm) hour and covers through 18:59; nothing scans at
  or after 19:00 (7pm close). Weekends idle. Confirmed intended.

## Hosting

DigitalOcean spine (droplet + managed Postgres with pgvector). GPU burst tier
(Lightning AI / DO GPU) is deferred to content generation and self-hosted models.

## Model and the gateway seam

Claude Agent SDK harness behind a LiteLLM gateway via ANTHROPIC_BASE_URL from day
one, even while pointing at Claude. Claude on judgment/draft agents; cheap models
routed to scan/score later. Claude-specific features (prompt caching, extended
thinking) sit behind capability flags. Crew logic stays in our layer, not buried
in SDK constructs.

## Memory

The pgvector content ledger is the spine we build and own. Mem0 is optional as
the learned/episodic extraction layer; `learned_memory` is the seam.

## Optimizer

Recommend-only in v1. Bounded action space: topic, format mix, posting time,
hook style, cadence within a range. Objective is engagement per unit of human
approval effort; rising kill rate and latency are penalised. Guardrail metrics
included. It cannot touch the no-go list, the reply cap, or budget, and can never
post without approval.

## Dashboard

A purpose-built ops console (not Metabase): a mobile-first approval surface plus
a desktop monitoring console, ordered by urgency of human attention.

## Timezone

Africa/Lagos (WAT). Scan hourly during business hours on business days.
