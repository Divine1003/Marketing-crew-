# Run-state — Local pilot (pre-go-live)

> Append-only; must survive a context reset. Calibrated honesty: done vs pending.

## Status: BUILT & OFFLINE-VALIDATED — real run PENDING (needs user's model + Telegram tokens)

A laptop-runnable pilot that has the agent produce a monthly content calendar + a
market-research brief and push both to Telegram for approval, with NO Postgres/droplet.
Passes a 22-check offline suite; the CLI runs end-to-end in `--dry-run`. No real model
call and no real Telegram send have happened here (sandbox has no network).

## Why it exists
User asked, before go-live, to run locally, let the agent run, and get a monthly calendar
+ market research pushed to Telegram for approval. This is that loop, decoupled from the
production DB.

## Deliverables — state
- [x] `surfaces/telegram.py` — real Telegram client (send message/document, approval
      inline keyboard, long-poll `await_decision` — no webhook needed) + InMemory transport.
- [x] `pilot/agent_io.py` — `complete_json` (model → parsed JSON) + `PilotStore` (local
      artifact + `decisions.jsonl`; the no-DB stand-in for the ledger).
- [x] `pilot/research.py` — market-research brief generator (competitor watch, sector
      signals, opportunities, risks, recommended focus) + markdown render.
- [x] `pilot/content_calendar.py` — deterministic business-day slots × per-platform
      cadence, agent-filled pillar/topic/format/hook, no-go screened; md + csv render.
      (Named `content_calendar` to avoid shadowing stdlib `calendar`.)
- [x] `pilot/run.py` — CLI: generate → store → push to Telegram → await approval → record.
      Flags: `--month`, `--dry-run`, `--send`, `--await`, `--out`.
- [x] `docs/local-pilot.md` — how to run (dry-run + real, env, tokens, tuning).

## Verified OFFLINE (mock model + in-memory Telegram + temp store)
- [x] research brief parses to all five sections + renders md with the no-advice note.
- [x] month slots are weekday-only, per-platform cadence; calendar fills 1:1 with slots.
- [x] **no-go screen drops a clinical-advice slot** (insulin-dosing) and counts it; clean
      slots kept.
- [x] Telegram: sendMessage carries the Approve/Request-changes keyboard; sendDocument
      uploads; `await_decision` returns the tapped choice; callback acknowledged.
- [x] full `run_pilot`: research + calendar + csv written; 1 screened out; decision
      captured and appended to `decisions.jsonl`.
- CLI dry-run produced a real sample: `/mnt/user-data/outputs/pilot-sample/` (47 posts,
  1 screened out, decision=approve).

## PENDING — real run (user's machine)
- [ ] Set env: `ANTHROPIC_BASE_URL` + `ANTHROPIC_API_KEY` (Anthropic direct or local
      gateway), `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.
- [ ] `pip install -r requirements.txt` (uses `requests` for Telegram).
- [ ] `python pilot/run.py --month <YYYY-MM> --send --await` → confirm the brief +
      calendar arrive in Telegram and the Approve/Request-changes tap is captured.
- [ ] Review real (non-mock) topic quality; tune `canon/voice.md` + `DEFAULT_CADENCE`.

## Seams to production
- Generators return data; `PilotStore` persists locally now, the ledger later — same calls.
- Telegram client is the same one Stream F's fast-lane bot will use (real transport).
- The no-go screen is the scanner's, so the clinical boundary matches production exactly.
- "Request changes" currently just records the decision; a revise-loop (regenerate with
  notes) is a small follow-up if wanted.

## Next
- Real run on the user's laptop with tokens; then fold the approved monthly plan into the
  weekly pack flow (Stream E) at go-live.

## UPDATE — subscription auth via Agent SDK (--sdk)
- Added `crew/model_sdk.py` (AgentSDKClient): drop-in for ModelClient.complete that routes
  through `claude_agent_sdk.query()` → runs on the user's Pro/Max plan (monthly Agent SDK
  credit), not pay-as-you-go API credits. Lazy SDK import; `query_fn` injectable for tests.
- `pilot/run.py --sdk`: builds the SDK client and unsets ANTHROPIC_API_KEY in-process
  (it silently overrides subscription auth otherwise), with a printed warning.
- Verified offline: 4 new checks (SDK client returns text from AssistantMessage/TextBlock;
  complete_json parses SDK output; full run_pilot drives end-to-end on the SDK client).
  Pilot suite now 26 checks.
- Compliance: calls the Agent SDK proper (sanctioned), does NOT forward an OAuth token into
  a raw HTTP client. Individual-use credit; production scale still uses an API key.
- PENDING (user machine): `pip install claude-agent-sdk`, Node.js present, `claude setup-token`,
  ensure ANTHROPIC_API_KEY unset, then `python pilot/run.py --month <M> --send --await --sdk`.

## UPDATE — output formats reworked (research message, PDF+Excel, group chat)
- Research: now a NATIVE Telegram message (parse_mode=HTML) in the group — bold headings,
  bullets, no markdown symbols. Sections renamed: Competitive Landscape, Key Trends,
  Opportunities, Risks, Recommended Focus Themes. No file. `research.render_telegram()`
  returns <=4096-char message chunks.
- Calendar → two outputs:
  • PDF (reportlab) sent to the group as the approval copy with Approve/Request-changes
    buttons attached to the document; per post: date, platform, pillar, format, hook, full
    caption, link placement, hashtags. Unicode-safe font resolver (DejaVu/Arial/Segoe →
    Helvetica+sanitize fallback).
  • Excel (openpyxl) saved to local_out/calendar.xlsx as the working copy: date, platform,
    pillar, topic, format, hook, caption, link placement, hashtags, status. Not sent.
- Calendar model output now includes caption + hashtags; link placement DERIVED per platform
  (LinkedIn/X first comment, IG bio, FB body); status defaults to "Draft". Dropped md + csv.
- Telegram client: send_message gains parse_mode; send_document gains approval buttons.
- Group chat: build_telegram uses TELEGRAM_GROUP_CHAT_ID if set, else TELEGRAM_CHAT_ID.
- New deps: openpyxl, reportlab (both pure-Python, install clean on Windows/3.14).
- Verified offline: 29 pilot checks incl. a REAL rendered PDF (%PDF- header) + xlsx schema,
  research message formatting (renamed sections, no markdown), buttons-on-document, group id.
- PENDING (user machine): pip install openpyxl reportlab; set TELEGRAM_GROUP_CHAT_ID; run
  `python pilot/run.py --month <M> --send --await --sdk`.
- Open follow-up: "Request changes" still only records the choice (no revise loop yet).

## UPDATE — hardened for reliability (chunked generation + graceful degradation)
- Calendar now generates WEEK BY WEEK (small chunks) instead of one giant response —
  removes truncation risk. A week that fails to parse (even after retry) is SKIPPED with
  a warning; the run completes with whatever succeeded.
- complete_json: firmer JSON-only instruction + one automatic retry; on total failure it
  raises a plain-English "usually transient — re-run" message (no traceback), with a
  snippet of the model reply.
- parse_json: tolerates code fences, preamble, AND trailing prose (raw_decode fallback).
- run_pilot resilience: research failure -> falls back to DEFAULT_FOCUS and still posts a
  note; empty calendar -> sends a "please re-run" message and returns cleanly (no crash).
- 35 pilot checks incl. resilience: all-junk model -> no entries no exception; one bad week
  skipped others kept; empty-calendar graceful exit; retry recovers prose->JSON.
- Net: no unhandled exception path remains in the pilot for model-output problems. Genuine
  errors (missing env, auth) still surface with clear messages.

## UPDATE — revise loop on "Request changes"
- Tapping Request changes now: bot asks "What would you like to change?", waits for a text
  reply (await_text_reply), regenerates the calendar with those notes (generate_calendar
  revision_notes=...), and re-sends the updated PDF with buttons. Loops until Approve,
  capped at MAX_REVISION_ROUNDS=3; timeouts and empty results exit cleanly.
- TelegramClient now keeps a persistent update offset across await calls so the initial
  tap / prior messages are never re-read; InMemory transport is offset-based to match.
- decisions.jsonl records revision_rounds. 43 pilot checks (offset persistence, revise
  loop end-to-end incl. 2 PDFs sent, notes reach the generation prompt).

## UPDATE — research delivered as a branded one-page PDF (logo + brand colours)
- Research is now an informational one-page PDF (NOT for approval): brand palette
  (#0B0C7D main, #5FD9FA accent, #4392F5 Verify tags), Plural logo lockup (pilot/assets/
  plural_logo.png), snapshot KPI tiles each flagged VERIFY, 2x2 sections grid, an
  EVENTS TO CONSIDER block (SPEAK/EXHIBIT/ATTEND), and the dark focus block.
- Flexible/one-page: render_research_pdf takes variable stats/sections/events/focus and
  KeepInFrame(mode=shrink) guarantees a single page.
- research.generate_research now also returns stats[] and events[]; run_pilot renders the
  PDF and sends it as a plain document (no buttons); calendar PDF keeps the approve/revise.
- 44 pilot checks (incl. research PDF renders one page). Logo asset shipped in the tarball.
- NEXT (this round): calendar -> HTML with per-platform monthly post counts; post visuals
  via Claude-designed HTML/CSS.

## UPDATE — calendar delivered as HTML (per-platform post counts)
- Calendar is now a branded, self-contained HTML file (calendar.html) — replaces the PDF.
  Header logo lockup + brand colours; a per-platform SUMMARY row (LinkedIn/X/Instagram/
  Facebook counts + Total for the month); posts grouped by week (with per-week counts) as
  colour-coded cards showing date, platform, pillar, format, link placement, status, hook,
  caption, hashtags. Logo embedded as base64 (single portable file). Responsive + print CSS.
- render_pdf removed from content_calendar; render_html + platform_counts added.
- run_pilot sends calendar.html as the approval document (buttons attached), with the
  per-platform breakdown in the Telegram caption; Excel working copy still saved locally;
  revise loop re-sends the updated HTML. research stays a PDF (informational).
- 47 pilot checks. NEXT: post visuals via Claude-designed HTML/CSS.

## UPDATE — Claude-designed post visuals (HTML/CSS tiles)
- pilot/post_visual.py: branded 1080x1080 social tiles designed in HTML/CSS (pillar eyebrow
  + hook headline + logo lockup + platform tag), 3 rotating variants (indigo / light /
  cyan-diagonal). render_gallery() writes a single reviewable visuals.html (one tile per
  post); export_pngs() rasterises to 1080px PNGs IF wkhtmltoimage is present (graceful 0
  otherwise — HTML tiles are the deliverable).
- run_pilot always writes local_out/visuals.html; --visuals-png also writes PNG tiles.
  Regenerated on revise. Not sent to Telegram (local design deliverable).
- 51 pilot checks (gallery per-post, variants, hook rendered, PNG export path).
- Round complete: research PDF + HTML calendar + post visuals all built & offline-validated.

## UPDATE — official brand logo + pillar-driven planning (from brand guide)
- Extracted logo assets from Plural_Guide.pdf: pilot/assets/plural_logo.png (full colour),
  plural_logo_white.png (white, for dark bg), plural_icon.png. Brand rule applied:
  white logo on the indigo bands/tiles, full colour on light. (reportlab RGBA is unreliable,
  so the PDF composites the white logo onto indigo first; tile foot is absolute-positioned so
  the rasteriser places it correctly.)
- Calendar now planned by the guide's CONTENT PILLARS + posting frequencies (Product & How-To
  2/mo, Hospital POV 1/wk, Clinical Education 2/wk, Patient Stories 1/wk, Policy & Systems
  2/mo, Employer/People 1/wk), each rotated across its preferred platforms — ~28 posts/month
  vs the old 47. pillar_slots() replaces the platform-cadence slots inside generate_calendar
  (month_slots kept as legacy). Positioning statement + brand-voice-by-audience added to the
  generation prompt. "Clinical Education" clarified as product/workflow education (never
  medical advice); no-go screen still enforced.
- 55 pilot checks. Per-platform counts still shown in the HTML calendar + Telegram caption.

## UPDATE — research brief layout: executive summary + vertical snapshot sidebar
- Top stats row replaced by an EXECUTIVE SUMMARY callout (new research.summary field, model
  produces executive_summary). Stats moved to a NARROW vertical left sidebar (~4.2cm, indigo)
  with each figure stacked over its label (fixes the label-overlap bug). Verify pills removed
  (single caveat line kept in the sidebar). Sections stack in the right column beside the
  sidebar; events + focus full width below. White logo on the band. 56 pilot checks.

## UPDATE — publish calendar to GitHub, send a link (--publish)
- pilot/publish.py: publish_github() commits calendar.html to a repo via the Contents API
  (create/update with sha) and returns the GitHub Pages URL; build_publisher_from_env()
  reads GITHUB_REPO/GITHUB_TOKEN(/BRANCH/PATH_PREFIX/PAGES_BASE). HTTP injectable for tests.
- run.py --publish: _send_calendar publishes and sends a Telegram MESSAGE with the hosted
  link + Approve/Request-changes buttons (per-month stable path 'YYYY-MM.html'); falls back
  to sending the file if publish fails/unconfigured. Revise loop re-publishes same URL.
- 62 pilot checks (publish create/update, link-with-buttons delivery, link-not-file).
- PENDING (user): create repo + enable Pages, PAT with repo scope, set env, run --publish.

## UPDATE — prompts externalised to a prompts/ folder
- New prompts/ folder holds the editable prompt text: research.system.txt, research.user.txt,
  calendar.system.txt, calendar.user.txt + README (placeholders + edit rules). pilot/
  prompt_loader.py loads them and fills {{placeholders}} (JSON braces preserved).
- research.py + content_calendar.py no longer hold inline _SYSTEM/_USER; they render from the
  files. Non-devs can retune tone/instructions without touching code (output-shape lines and
  HARD RULE must stay). 68 pilot checks.

## UPDATE — reviewer fixes: docstring, .md prompts, cadence note
- content_calendar.py docstring corrected: calendar renders HTML (published to a link) +
  Excel, planned from content pillars (was stale "PDF + per-platform weekly cadence").
- Prompt files renamed .txt -> .md (research/calendar system+user); loader calls + tests +
  README updated. DEFAULT_CADENCE comment clarified: per-WEEK per-platform, legacy (month_slots
  only); the ACTIVE planner uses CONTENT_PILLARS (per_week x weeks, or per_month). 68 checks.

## UPDATE — growth cadence (per-platform weekly volumes, flexible)
- New PLATFORM_CADENCE drives volume: LinkedIn 5/wk (max 1/day), X 7-10/wk (flexible range
  picked per week), Instagram 3/wk feed, Facebook 3/wk. Instagram Stories (3-5/day) noted as
  always-on (reactive lanes), NOT calendared. cadence_slots() plans (date,platform,pillar):
  per-week volume (int or range) scaled by each week's business-day fraction, spread with
  a per-day cap, each slot tagged with a pillar that uses that platform (theme still from the
  guide). Deterministic per month (seeded). generate_calendar now uses cadence_slots;
  pillar_slots + month_slots kept. Aug 2026 ~ LinkedIn 21 / X 40 / IG 13 / FB 13.
- Mock week arrays enlarged to 40 to cover higher weekly volume. 73 pilot checks.

## UPDATE — prompt fixes + trends wired + 3 new research sections
- Prompts corrected: research + calendar now frame Plural as a full product suite (NeoEHR
  EHR/hospital mgmt, NeoPharmacy, myNeoHealth) — no single "flagship for clinics". Research
  scope widened to Nigeria + Africa home market with required global health-tech coverage.
- trends WIRED end-to-end (feeds the reactive engine): research.system prompt outputs `trends`;
  research.py parses it + 3 new named sections; Research dataclass gains trends,
  fintech_health_finance, social_media_intelligence, global_healthtech_trends.
- research PDF now renders those as sections: core 4 beside the stats sidebar, then a 2x2 grid
  of Trends to React To / Fintech & Health Finance / Social Media Intelligence / Global
  Health-Tech Trends, then events + focus. One-page shrink removed → brief flows to ~2 pages.
- Calendar prompt: reuse/remix from website + socials + raw footage, video formats, content
  spans company/products/general themes, drafted from research at per-platform frequency.
- 74 pilot checks. NOTE: reactive engine consuming `trends` live is the go-live wiring.

## UPDATE — central brand config (single source of truth) + NeoInsure
- NEW canon/brand.yaml: name, home_market, positioning, FULL product suite (NeoEHR,
  NeoPharmacy, myNeoHealth, NeoInsure), competitors. pilot/brand.py loads it (NAME,
  POSITIONING, PRODUCTS, COMPETITORS, products_line()). Edit the brand in ONE place now.
- Prompts inject {{products}}/{{home_market}} from the config; research must cover ALL
  products (was missing NeoInsure, and products were hardcoded in prompts). run.py brand name
  + competitors, content_calendar POSITIONING now come from the config. 78 pilot checks.
- NOTE: confirm the NeoInsure one-liner in canon/brand.yaml ("health insurance & claims").

## UPDATE — brand config corrected from plural.health (verified)
- Fetched plural.health + product pages. CORRECTIONS: product suite is NeoEHR,
  Neo PrimaryCare, NeoInsure, myNeo Health — NeoPharmacy was WRONG (not a Plural product);
  replaced with Neo PrimaryCare. Real positioning/tagline, audiences, offices (Abuja+Lagos),
  and OWNED CHANNELS (LinkedIn/X/Instagram/Facebook/YouTube URLs) added to canon/brand.yaml.
- Accurate product one-liners from the site (NeoEHR offline-first SSA EHR; NeoInsure for
  HMOs/state SHIAs; myNeo patient app iOS+Android, 65k+ users). brand test updated to the
  verified suite. 78 pilot checks, full regression green.
- CONFIRM: Neo PrimaryCare one-liner (no product page on site yet); competitors still assumed.

## UPDATE — NeoPharmacy added as PRE-LAUNCH
- canon/brand.yaml: products now carry status: live | pre-launch. NeoPharmacy added as
  pre-launch. products_line() tags it "[PRE-LAUNCH — do not promote as available]"; calendar
  prompt gains a HARD RULE (pre-launch = teasers/positioning/"coming soon" only, never
  "available now"). brand.prelaunch_names() helper. 79 pilot checks.

## UPDATE — competitors mapped per product line (from research)
- canon/brand.yaml competitors restructured from a flat EHR list to per-line groups:
  ehr_hospital (Helium Health, éClat, AjirMed, OneCare, Hyella), primary_care, insurance_claims
  (Curacel, Reliance Health), patient_app_telemedicine (Reliance, CribMD, eDokita, Wellahealth,
  HeliumDoc), pharmacy (PharmaPOS, OneHealth, Remedial Health — for pre-launch NeoPharmacy).
- brand.py: competitors_flat() (no-go screen) + competitors_block() (grouped, into research
  prompt). Sourced via web search. 81 pilot checks. CONFIRM/adjust lists as market shifts.

## UPDATE — scanner competitors now read from brand.yaml (removed sources.yaml duplicate)
- ROOT-CAUSE FIX for competitor drift: scanner/sources.yaml no longer holds its own
  competitors list (was stale: Helium Health/Reliance HMO/LifeBank). scanner/no_go.py
  _load_competitors() reads canon/brand.yaml (flattens the per-line dict), falls back to
  sources.yaml only if brand.yaml is missing. scan.py calls NoGoScreen.load() (no arg).
  sources.yaml line 19 replaced with a pointer comment. canon/brand.yaml is now the SINGLE
  source of truth for competitors across pilot + scanner. 25 scanner checks, full regression green.

## UPDATE — marketing-team feedback implemented (confirmed statuses + strategy)
- Product statuses (canon/brand.yaml): NeoEHR live; NeoInsure live but ENROLMENT ONLY
  (content must never imply claims); NeoPharmacy ACTIVE BETA (invite to beta, never "coming
  soon"); myNeo Health live. Neo PrimaryCare REMOVED entirely (does not exist) — also dropped
  from competitors. products_line() status-aware; beta_names() added.
- Testimonials HARD RULE in calendar prompt: never present testimonials/quotes/outcomes as
  real; label illustrative as "Sample scenario:"; applies to all pillars esp. Patient Stories.
- Pillar rebalance (value-first): Hospital POV, Pharmacy Business, Digital Transformation in
  Africa, AI in Healthcare, Policy and Revenue, Product Spotlight (allowed products only),
  Patient Stories (illustrative only), Engagement (polls/Qs/opinions/AMAs). Product promotion
  now ~20% of posts (was ~100%). Added 'poll' format.
- Buyer personas added to brand.yaml + injected into the calendar prompt.
- 82 pilot checks, full regression green.
