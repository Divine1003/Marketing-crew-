# Run the marketing crew on your own laptop

This lets one person run the crew locally and watch it work: the agents produce real output in a
terminal, and the dashboard opens in a browser showing that real output — not fake screenshots. No
cloud servers, no database to install, no API key to generate.

Everything runs in memory for the length of the run. Close the windows and it is gone. The data is
clearly-labelled **demo** data (DemoEHR, Demo Clinic, and so on) — it is not real Plural data, and the
real brand rules files are never touched.

---

## What you need first (once)

1. **Python 3.11+** — check by opening a terminal and typing `python --version`.
2. **Node.js 18+** — check with `node --version`.
3. The dashboard's packages, installed once:
   ```
   cd frontend
   npm install
   cd ..
   ```
   (`requests`, for the optional Telegram step, is the only other thing — most machines already have it.)

You do **not** need an Anthropic API key. The one place a model writes a sentence uses your existing
Claude Code sign-in. By default even that is skipped and a fixed sentence is used, so the demo runs
with nothing to set up.

---

## The short version

Open a terminal in the project folder and run:

**Windows:**
```
powershell -ExecutionPolicy Bypass -File local\start.ps1
```

**Mac / Linux / Git Bash:**
```
bash local/start.sh
```

This does three things: prints the crew chain (Scout → Researcher → Editor), opens the **backend**
(the data server) in one window, and opens the **dashboard** in another. Then:

1. Open **http://localhost:3000** in your browser.
2. Type **`dare@demo.test`** and press **Send me a link**.
3. Look at the **backend window** for a line that says `SIGN-IN LINK`. Copy that whole link and paste
   it into your browser. You are now signed in and looking at real data.

That is it. If the short version works, you can stop reading.

---

## The step-by-step version (two terminals)

If the one-command script does not behave, run the two pieces yourself. It is the same thing.

**Terminal 1 — the backend (data + your sign-in link):**
```
python local/server.py
```
You will see the chain summary and then `local backend on http://localhost:8787`. Leave this window
open — this is where your sign-in link appears.

**Terminal 2 — the dashboard:**
```
cd frontend
npm run dev
```
Wait for `Ready`. The first start compiles for about ten seconds.

**Then, in your browser:**
1. Go to **http://localhost:3000**. Every page bounces you to the sign-in screen — that is the gate
   working; no screen is viewable without signing in.
2. Enter **`dare@demo.test`** (the only demo accounts are `dare@demo.test`, `ife@demo.test`,
   `nuru@demo.test` — an unknown email is refused, there is no public sign-up).
3. Press **Send me a link**. The page says "look in the backend terminal".
4. Switch to **Terminal 1**, copy the `SIGN-IN LINK`, paste it into the browser. You land on **Fast
   lane**, signed in.

**What you should see (all real, from this run's chain):**
- **Fast lane** — the reply Scout surfaced from a real signal ("keep records during long power cuts").
  Approve / Reject here writes to the real ledger.
- **Review** — the actual sentence the Editor wrote ("Downtime is a workflow problem, not an IT one…").
- **Console → Proposals** — the claim the Researcher could not use, raised as a proposal for an admin.
- **Console** — reach tiles computed from the run ("144% of target"), not made-up numbers.
- **Console → Products / Customers / People** — the seeded demo canon.

---

## See just the chain (no browser)

To watch only the agents run and print what they did:
```
python local/demo_ledger.py
```

To have the real model write the Editor's sentence (uses your Claude Code sign-in, no API key):
```
CREW_MODEL=sdk python local/demo_ledger.py     # Windows PowerShell: $env:CREW_MODEL="sdk"; python local\demo_ledger.py
```

---

## The one real end-to-end proof: Telegram

This posts a fast-lane card into a **real** Telegram group and turns your tap into a real ledger change.

1. Copy `.env.example` to `.env` and fill in the two Telegram values (instructions are in the file).
   `.env` is private and never committed.
2. Run:
   ```
   python local/telegram_send.py
   ```
   A card appears in your group with **Approve** / **Request changes** buttons. Tap one. The terminal
   shows the ledger row change state, and reports the approval — the same row the web Fast lane uses.

**No Telegram set up yet?** Run the offline version, which proves the tap→ledger logic with a scripted
tap and no network or credentials:
```
python local/telegram_send.py --demo
```

### Send the weekly research brief as a PDF

Researcher writes a full weekly brief (sector movement, competitor watch, lessons, tactics, what people
ask, and disagreements named but not settled). To send this run's brief to the group as a PDF document:
```
python local/telegram_send.py --brief          # real send (needs .env)
python local/telegram_send.py --brief --demo    # offline: render the PDF + show the upload, no network
```

---

## If a step fails

- **"port already in use"** — an old copy is still running. Close old terminal windows, or on Windows:
  `netstat -ano | findstr :3000` then `taskkill /PID <the-number> /F` (same for `:8787`).
- **The dashboard shows an error instead of data** — the backend window is not running, or not on port
  8787. Start Terminal 1 first, wait for its banner, then reload the browser.
- **"No account for that email"** — use `dare@demo.test`. Only admin-added people can sign in; that is
  intentional, not a bug.
- **The sign-in link says "expired or already used"** — links are single-use and short-lived. Just
  press **Send me a link** again for a fresh one.
- **`npm install` / `npm run dev` not found** — install Node.js (18+), then run `npm install` inside
  `frontend` once.

---

## What is real and what is stubbed (so nothing surprises you)

- **Real:** the agent chain (Scout gates and sorts, Researcher checks claims, Editor writes), the
  brand-rule gates, the approval rules (two approvers), the analytics that feed the console tiles, the
  sign-in check and magic-link verify, the Telegram post and tap → ledger change, and the model call if
  you opt in with `CREW_MODEL=sdk`.
- **Stubbed for local, on purpose:**
  - The **database** is in memory (the same fake ledger the test suite uses), not Postgres — so there
    is nothing to install. State resets each run.
  - The **sign-in link** prints to the terminal instead of being emailed (no email sender is set up).
  - The Review screen shows a **real weekly calendar** — Editor plans the whole week and Art Director
    runs its real decision loop (brief → candidates → critique → pick). But **no image provider has
    been chosen yet** (decisions.md §10), so the pictures are clearly-labelled **placeholders** (a
    plain card with the caption), not real generated art. No image API is called.
