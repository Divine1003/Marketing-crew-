# Front-end — console + screens (run state)

Built 2026-07-16. Working repo: `c:\Users\HP\Desktop\plural-marketing-crew`, app under `frontend/`.
This is the Next.js console + screens that Streams C and I flagged as PENDING Track 0 — the front-end
those streams' domain logic was written to serve, built from the supplied interface design.

## Done (verified) — `next build` compiles + type-checks; served on :3210 returns 200

- **Next.js 15.5, App Router, TypeScript, strict.** `npm install` + `npx next build` succeed (4 static
  pages). `next start` serves; the page renders every section.
- **Real navigable routes** (restructured 2026-07-16 from the initial one-scrolling-page layout):
  `/` → redirect to `/fast-lane`; `/fast-lane`, `/review`, `/console` (+ sub-nav to `/console/people`
  `/console/products` `/console/customers` `/console/proposals`), `/login` standalone, and
  `/design-reference` (the old all-in-one, kept INTERNAL, not linked). A persistent top nav is on every
  app screen; everyone lands on `/fast-lane`; no role gating. The screen components were not changed —
  only which route renders each. Verified: each route serves only its own screen (isolation), the nav
  is on every app route, `/` returns 307 → `/fast-lane`.
- **Design system ported** to `app/globals.css` (green = approved, navy = interactive, brick = reject;
  dark mode kept; the status-spine signature). Encoding artifacts from the paste normalised (₦, ·, →,
  ↑/↓, straight quotes).
- **Typed API-client seam** (`lib/api.ts` + `lib/types.ts`): one place the console talks to the crew,
  returning fixtures today, each mapping 1:1 to a built Python domain op (`console/`, `surfaces/`,
  `dashboard/`). To go live, swap a fixture body for a `fetch` and keep the signature.
- **Corrected against canon:** products are the real four (NeoEHR, NeoInsure, NeoPharmacy, myNeo
  Health). Verified: the mock's fabricated `Neo PrimaryCare` / `NIBEX` are absent; NeoInsure carries
  "enrolment only, never imply claims" and NeoPharmacy "in build, never present tense", matching X0.

## Verification

- `next build` → ✓ compiled, ✓ types, 4/4 static pages.
- served + curled: HTTP 200; present — Console, Fast lane, Review a post, NeoPharmacy, myNeo Health,
  "Nobody has opened these", "Worth replying until", ₦150bn; absent — Neo PrimaryCare, NIBEX.

## Sign-in gate (added 2026-07-16)

- **No screen is viewable without a session.** `frontend/middleware.ts` redirects any signed-out
  request (except `/login`) to `/login`; a signed-in request to `/login` bounces to `/fast-lane`.
  Presence of the `crew_session` cookie is the gate — **no role check**, everyone signed in gets the
  same nav and the same default screen.
- **`/design-reference` is gated too** — it renders the same customer/console data, so leaving it open
  would be a hole in "no screen without a session." (Reversible if it should be public for design-sharing.)
- Sign-in: the SignIn form posts to a server action (`app/actions.ts signInAction`) that sets the
  session cookie and redirects to `/fast-lane`. This action stands in for the magic-link VERIFY step
  (`console/auth.verify_magic_link`) offline — the ONE piece stubbed because there is no email
  round-trip yet (Track 0). The send step maps to `console/auth.issue_magic_link` (`api.auth.sendLink`).
  The nav's "Sign in" link became a **Sign out** action.
- Verified by real requests: signed-out → every route 307 → `/login`; `/login` 200; with the cookie →
  routes 200, `/login` and `/` → 307 `/fast-lane`. (The form POST itself is a Next server-action
  protocol call, not curl-driven; both halves — cookie-set and cookie-gate — are verified independently.)
- `console/auth.py` was **not** touched; the frontend gate needed no backend change.

## PENDING (Track 0)

- Live backend: the crew API + managed Postgres behind `lib/api.ts` (fixtures until then).
- Emailed sign-in link delivery (SPF/DKIM sender, §T0) and the live Telegram fast-lane client.
- Deploy to the DigitalOcean droplet alongside the crew, per decisions.md §5.
