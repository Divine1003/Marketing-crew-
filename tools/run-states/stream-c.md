# Stream C — Console, part one: auth and canon (run state)

Dispatched 2026-07-15. Working repo: `c:\Users\HP\Desktop\plural-marketing-crew`.
Built the console's domain layer and proved it against the fake ledger; the Next.js UI + live
Postgres are PENDING Track 0, same pattern as Streams A/B.

## Pre-flight (reported before building)

- **No Next.js app exists** (no package.json / .tsx / next.config). The old `dashboard/` is Python —
  the OLD plan's Stream G (analytics + a static `design-mockup.html`), not this console. Auth, canon
  CRUD and the proposal inbox are all genuinely new.
- **Stream-letter remap.** In the OLD plan Stream C was the scanner; in the NEW plan Stream C is the
  console. The old scanner run state was preserved as `tools/run-states/stream-c-old-scanner.md`
  (the scanner code + its 26-check suite are untouched and still green; in the new plan the scanner
  is Scout's tool, Stream D). This `stream-c.md` is now the console.

## Done (offline, verified) — `tests/test_stream_c.py` = 23 passed, 0 failed

Domain layer in a new `console/` package, over the `Ledger` interface:

- **`console/auth.py` — sign in by link, people, roles.** No passwords, **no public sign up**: an
  admin adds a person (email + Telegram + role in admin|first|second|viewer); only a known, active
  person can be issued a magic link; links are single-use and expire (15 min). Verified: admin-only
  person creation, unknown-email refused, verify→session, single-use, expiry.
- **`console/canon.py` — admin CRUD.** add_customer, mark_customer_former (agents stop naming from
  that day; published posts stay up), set_product (status AND may_mention AND description_line as
  separate fields), set_customer_consent (per-scope), add_claim (admin approval sets active=true),
  add_campaign (owner + end date required, or it is refused), add_awareness_day (defaults to a FLAG
  gate). **Every function requires an admin actor.**
- **`console/proposals.py` — the canon-proposal inbox.** An agent submits a proposal; it sits pending;
  an admin approves (applies the change as admin + writes an audit) or rejects (canon untouched).
  An agent cannot approve.
- **Fake ledger extended** (people, magic links, canon writers, canon_proposal, audit) — dumb stores;
  role enforcement lives in `console/` (app layer) and, in production, in the `crew_agent` grant
  (0001_init.sql).
- Full offline gate green: run_offline 24, scanner 26, pipeline 17, surfaces 23, dashboard 26,
  lanes 25, optimizer 21, stream_a 67, stream_b 33, **stream_c 23**. `run_all.py` → ALL PASSED.

## §8 "done when" — status

- [x] an admin can add a customer, mark one former, and set a product to building with a description
  line — verified.
- [x] an agent proposal sits in the inbox until approved — verified (approve applies+audits; reject
  leaves canon untouched; an agent cannot approve).
- [x] no agent can write a table — verified at the app layer (canon writes require admin; an agent's
  only path is a proposal) AND backed by the DB grant in 0001_init.sql. *The DB-level refusal itself
  is PENDING Track 0 (no live Postgres to run `INSERT` as crew_agent against).*

## Flagged / PENDING (not silently skipped)

- **The Next.js UI is PENDING Track 0.** What exists is the console's domain logic (auth, roles,
  canon CRUD, proposal inbox) — the substance the UI calls. The pages, the emailed-link delivery
  (needs the verified sender from Track 0/§T0), and the live Postgres are not built. The Python
  `console/` layer is where the rules live and are tested; a Next.js layer calls the same rules
  (or reimplements them talking to Postgres as `crew_admin`).
- **Awareness days / campaigns / consent editing** are implemented as domain functions but have no
  UI yet (same PENDING as above).
- Emailed sign-in link delivery depends on the SPF/DKIM sender in Track 0 — the token issue/verify
  logic is done; the actual email send is not.
