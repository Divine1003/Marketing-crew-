# Local test mode (run state)

Built 2026-07-16. Lets a non-technical person run the crew locally and watch it work: the real
Scout→Researcher→Editor chain in a terminal, and the real dashboard in a browser showing that run's
output. No cloud infra. Guide: `LOCAL_RUN.md`. One-command starters: `local/start.ps1` / `local/start.sh`.

## Pieces

- **`local/demo_ledger.py`** — the "database": the in-memory fake ledger the test suite uses, seeded
  with clearly-DEMO canon (DemoEHR/DemoPay/DemoLabs, Demo Clinic, one approved demo claim, approvers,
  targets, a campaign), then driven through the REAL chain (Scout gate/sort/label → fast-lane reply;
  Researcher claim-check → a raised proposal for the missing claim; Editor plan → a finished draft).
  `build()` returns `(ledger, summary)`. Chose the fake ledger over Postgres: no §7 Postgres ledger
  exists yet (Track 0) and Postgres means Docker + migrations — not a small first-run cost; the domain
  logic and numbers are identical, just in memory.
- **`local/server.py`** — stdlib `http.server` (no Flask/FastAPI install) holding ONE ledger from
  `build()`. Serves the shapes `frontend/lib/api.ts` expects: products, customers, proposals, people,
  console tiles/campaigns/funnel, fast-lane card, review draft, and auth (send-link prints the magic
  link to the terminal; verify). Default port 8787.
- **`frontend/lib/api.ts`** — fixture bodies REPLACED with real `fetch(CREW_API_URL, {no-store})`,
  signatures unchanged. The five data screens (Console, Products, Customers, Proposals, People) went
  real with no component change. FastLane + Review were split into a server-fetch page + the existing
  client shell fed real props (the real Scout reply / Editor caption); FastLane Approve/Reject calls
  `surfaces/fastlane.act` on the real ledger via a server action.
- **Sign-in** — real magic-link. `signInAction` calls `console/auth.issue_magic_link` (backend prints
  the link, no email locally = Track 0); `/auth/callback` route does the real `verify_magic_link` and
  sets the `crew_session` cookie; `/auth/callback` added to middleware PUBLIC. The gate is NOT bypassed.
- **`local/telegram_send.py`** — posts this run's fast-lane card to REAL Telegram (Approve / Request-
  changes buttons), long-polls the tap, and mutates the real ledger row — same content_item the web
  Fast lane uses. Reads `TELEGRAM_BOT_TOKEN` / `TELEGRAM_GROUP_CHAT_ID` from `.env` (gitignored;
  `.env.example` provided). `--demo` proves the tap→ledger logic offline via `InMemoryTelegramTransport`.
- **Models** — the one model write (Editor caption) is scripted by default; `CREW_MODEL=sdk` uses the
  Claude Agent SDK on the existing Claude Code login (pops `ANTHROPIC_API_KEY` in-process). No API key.

## Verified (against a running backend, 2026-07-16)

- Chain: Scout scan_items=3/surfaced=2/blocked=1, Researcher raised the claim-gap proposal, Editor
  planned ci-9. `demo_ledger.py` prints it.
- Gate: signed-out `/fast-lane /review /console /console/*` → 307 `/login`.
- Auth: send-link for `dare@demo.test` prints a link; unknown email refused; `/auth/callback?token=`
  → 307 `/fast-lane` + `crew_session` set. Single-use link.
- Real data on screens: fast-lane shows the Scout signal; review shows the Editor caption; proposals
  shows "DemoPay moved billions…"; console shows "144% of target" (from the run's snapshots).
- Ledger mutation: `/api/fastlane/act` approve (first) → approved/1; second approver → approved/2.
- Telegram `--demo`: approve tap → ci-2 state drafted→approved, approval logged.
- `CREW_MODEL=sdk` produced a live caption on the Claude Code login with no `ANTHROPIC_API_KEY`.
- `npx tsc --noEmit` clean.

## Weekly calendar + brief + Art Director (added 2026-07-16, "local run fixes" dispatch)

- **Review advance bug fixed.** Approving a post advances to the next in the pack. The queue
  transitions live in `frontend/lib/reviewNav.ts` (pure: `advance`/`recordDecision`/`isDone`/`counts`)
  and `Review.tsx` calls them from the buttons. Node-simulated: clicking Approve walks 1→…→9 and
  completes. No leftover "Post 4 of 11 / Friday pack / pharmacy-licence" design-reference content.
- **Full weekly calendar.** `demo_ledger.WEEK` seeds a real week of 9 Researcher suggestions across
  all five pillars and both audiences; Researcher validates them (+ one claim-gap → proposal); Editor
  `plan()` produces a 9-post calendar (`/api/review/calendar`), numbered against the real total.
- **Researcher brief as a document.** `_build_brief` builds the real `researcher.Brief` (5 sections +
  a named-not-settled disagreement); `local/brief_pdf.py` (reportlab) renders it; `telegram_send.py
  --brief` sends it as a Telegram **PDF document**. Verified sent to the real group (msg id 32).
  `/api/review/brief` also exposes it; the Review screen has a collapsible brief panel.
- **Art Director, real loop, placeholder images.** For each post `art_director.direct()` runs the real
  decision loop (find cleared asset → brief → score generated candidates against look.md → pick, or
  fall back to a type card). No image API: the picked `RenderedCard` is rasterised to a labelled
  PLACEHOLDER PNG **in memory** by `local/artwork.py` (`/api/art/<cid>.png`), tagged "placeholder — no
  image provider chosen yet" in the UI. This run: 7 generated, 2 type-card fallbacks (one real-scene →
  photo commissioned, one all-candidates-rejected), 4 candidates rejected on critique.
- Constraints held: DB stayed in-memory (FakeLedger; art bytes in memory; only the brief PDF is written
  to the OS temp dir as a document artifact). No real image API was called. Offline suite: 437 → 437,
  0 failed (only `local/` + `frontend/` changed; art_director/compositor/editor/researcher untouched).

## Stubbed for local, on purpose (Track 0)

- DB is in-memory (resets each run), not Postgres. Sign-in link prints to terminal, not emailed.
- Images are labelled placeholders — no image provider chosen yet (decisions.md §10). Art Director's
  decision loop is real; only the pixels are stubbed.
- The REAL Telegram sends need the operator's bot token — `--demo` proves the logic offline.
