# Plural crew — console front-end

The reviewer console and screens (Streams C + I), built from the interface design as a real Next.js
app (App Router, TypeScript). Green means approved and nothing else; navy is every interactive
element; brick is reject.

## Run

```bash
npm install
npm run dev      # http://localhost:3000
npm run build    # production build (verified: compiles + type-checks, 4 static pages)
```

## Routes (real navigable screens, not one scrolling page)

A persistent top nav (Fast lane · Review · Console) is on every app screen; everyone lands on
`/fast-lane`; nothing is gated by role (this is a dashboard, not a permissioned app).

- `/` → redirects to `/fast-lane`.
- `/fast-lane` — the mobile approval queue: approve → post → paste the link. SLA countdown, nudges,
  on-duty name, scoped reject reasons (`surfaces/fastlane.py`, `review_screen.py`). Only this screen.
- `/review` — the weekly desktop review: the four action tracks, the slide state machine, and the
  **self-composing summary line** (`Accept 1 & 2 · Regenerate 3 · Reject 4`); every reject scoped.
- `/console` — the admin area, with its own sub-nav. The overview is the monitoring dashboard: tiles
  (change-on-last-week + distance-from-target), the attention band (the four HITL counters), campaigns,
  the lead funnel (`dashboard/analytics.py`). Sub-pages:
  - `/console/people`, `/console/products`, `/console/customers`, `/console/proposals` — the canon
    controls (`console/canon.py`, `console/proposals.py`). Products use **real canon** (NeoEHR,
    NeoInsure, NeoPharmacy, myNeo Health) — the mock's `Neo PrimaryCare` / `NIBEX` were fabricated.
- `/login` — sign in by link, standalone (no app nav). It does not gate the app.
- `/design-reference` — INTERNAL: every screen on one page, as the original design showed them. Not
  the app; kept for reference only, not linked from the nav.

### App Router structure

```
app/
  layout.tsx            root (html/body/fonts/globals)
  page.tsx              → redirect('/fast-lane')
  login/page.tsx        sign in, no nav
  (app)/                route group — persistent top nav (components/Nav)
    layout.tsx
    fast-lane/page.tsx
    review/page.tsx
    console/
      layout.tsx        console sub-nav (components/ConsoleNav)
      page.tsx          monitoring overview
      people|products|customers|proposals/page.tsx
  design-reference/page.tsx   the old all-in-one (internal)
```

The screen components (FastLane, Review, Console, …) were **not** changed — only which route renders
each. `SectionHeader` is now used only by the design-reference page.

## The API seam

`lib/api.ts` is the ONE place the console talks to the crew. Every function returns fixture data today
so the UI runs offline (Track 0 unprovisioned), and each maps 1:1 to a domain operation already built
in Python: `console/` (auth, canon, proposals), `surfaces/` (review_screen, fastlane, friday),
`dashboard/` (analytics). To go live, replace a fixture body with a `fetch` to the crew API and keep
the signature — nothing else in the UI changes.

## Deliberate corrections vs the mock

- Real canon products, not the fabricated `Neo PrimaryCare` / `NIBEX`.
- `NeoInsure` described as "live, enrolment only — never imply it processes claims" and `NeoPharmacy`
  as "in build, open free beta — never present tense / never 'coming soon'", matching `brand.yaml` +
  the X0 findings.
- Encoding artifacts from the pasted design normalised (₦, ·, →, ↑/↓ arrows, straight quotes).

## Pending (Track 0)

The live backend (crew API + managed Postgres), the emailed sign-in delivery, and the Telegram
fast-lane client are Track-0 work. This app is the front-end; it renders and interacts against the
fixture seam until that lands.
