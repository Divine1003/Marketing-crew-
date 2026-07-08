# Local pilot — monthly calendar + research → Telegram approval

Run the crew on your laptop before go-live: the agent generates a **market-research
brief** (sent as a formatted Telegram message) and a **monthly content calendar** (a
**PDF** for approval in the group + an **Excel** working copy saved locally). **No
Postgres, no droplet** — the working copy and the approval decision land in a local folder.

This is a pre-go-live pilot to sanity-check output quality and the approval loop. The
same generators later write to the real ledger unchanged.

## What it does
1. **Research brief → a native Telegram message** in the group: bold headings, bullet
   points, no markdown symbols. Sections: Competitive Landscape, Key Trends, Opportunities,
   Risks, Recommended Focus Themes. No file attachment.
2. **Calendar → PDF** sent to the group as the approval copy (Telegram renders it inline).
   Each post shows date, platform, pillar, format, hook, full caption, link placement, and
   hashtags. Approve / Request-changes buttons appear directly below the PDF.
3. **Calendar → Excel** saved to `local_out/calendar.xlsx` as the editable working copy:
   one row per post with date, platform, pillar, topic, format, hook, caption, link
   placement, hashtags, and a status column. This is what the team works from after approval.
4. Every calendar slot runs through the **no-go screen** — clinical/health-advice drafts
   are dropped and counted (the brand gives no clinical advice).
5. Records the decision to `local_out/decisions.jsonl`.

## Dry run (no network, no tokens)
Proves the whole flow with a mock model + in-memory Telegram (auto-approves):
```bash
python pilot/run.py --month 2026-08 --dry-run --await
# -> local_out/calendar.pdf, calendar.xlsx, decisions.jsonl
```

## Real run
Needs Python 3.12+, `pip install PyYAML requests openpyxl reportlab` (PyYAML+requests
for the run, openpyxl for the Excel copy, reportlab for the PDF), and a Telegram bot.

**Send to a GROUP (recommended).** The approval copy should land in a team group, not a DM:
1. Create the bot with @BotFather (`/newbot`, copy the token).
2. Add the bot to your Telegram group. To let it read the group id, either make it an admin
   or message @BotFather `/setprivacy` → your bot → **Disable**.
3. Post any message in the group, then open
   `https://api.telegram.org/bot<TOKEN>/getUpdates` and read the group `chat.id` — it's a
   **negative** number (e.g. `-1001234567890`).
4. Set `TELEGRAM_GROUP_CHAT_ID` to that number. If it's set, the pilot sends there; if not,
   it falls back to `TELEGRAM_CHAT_ID` (a personal DM).

**Set env** (Windows Git Bash):
```bash
export ANTHROPIC_BASE_URL="https://api.anthropic.com"   # or your local gateway
export ANTHROPIC_API_KEY="sk-..."
export TELEGRAM_BOT_TOKEN="123456:ABC..."
export TELEGRAM_GROUP_CHAT_ID="-1001234567890"   # the group; omit to DM TELEGRAM_CHAT_ID
export TELEGRAM_CHAT_ID="<your chat id>"
```
Model routing is the same seam as production: point `ANTHROPIC_BASE_URL` at Anthropic
directly for the pilot, or at a local LiteLLM gateway if you're running one.

**3. Run**:
```bash
python pilot/run.py --month 2026-08 --send --await
```
The brief and calendar arrive in Telegram as documents; tap **Approve** or **Request
changes**. The decision is recorded locally. Drop `--await` to just deliver without
blocking for the tap.

## Run on your Claude subscription (no API credits) — `--sdk`
If you have Claude Pro or Max and don't want pay-as-you-go API billing, run through the
**Claude Agent SDK**, which uses your plan's monthly Agent SDK credit instead of API credits.

One-time setup:
```bash
# 1. Node.js must be installed (the Agent SDK bundles the Claude Code CLI, which needs Node)
# 2. Python SDK
pip install claude-agent-sdk
# 3. Authenticate against your subscription (opens a browser)
claude setup-token
```

Then run with `--sdk` and **make sure ANTHROPIC_API_KEY is not set** (if it is, it silently
overrides your subscription and bills API credits — the runner unsets it for you and warns):
```bash
# no ANTHROPIC_API_KEY needed on this path
python pilot/run.py --month 2026-08 --send --await --sdk
```
Notes:
- The Agent SDK monthly credit is for individual use — perfect for this pilot. Production at
  scale still uses an API key (the model seam makes that a config choice, not a rewrite).
- Optional: pin a model with `PILOT_SDK_MODEL` (e.g. `claude-sonnet-4-5`); otherwise the SDK's
  default is used.
- If you see `ANTHROPIC_API_KEY is set — it would shadow your subscription`, run
  `Remove-Item Env:ANTHROPIC_API_KEY` (PowerShell) and retry.

## Flags
- `--month YYYY-MM` — which month to plan (default: next month).
- `--dry-run` — mock model + in-memory Telegram, no network (great for a first look).
- `--send` — send to real Telegram (needs the tokens above).
- `--await` — block and wait for the approval tap (long-polls; no webhook needed).
- `--out DIR` — where artifacts go (default `local_out/`).

## Tuning
- Cadence per platform: `DEFAULT_CADENCE` in `pilot/content_calendar.py`
  (LinkedIn 3, X 4, Instagram 2, Facebook 2 per week — ratify with the team).
- Voice + competitors are read from the canon (`canon/voice.md`, `scanner/sources.yaml`);
  edit those to reshape the output — no code change.
- The no-go screen is the scanner's, so the clinical-advice boundary is enforced here too.

## Notes / boundaries
- Offline/dry-run uses canned model output, so the sample topics repeat; the real model
  produces varied, on-voice topics.
- The pilot does not post anything — it plans and gets approval. Publishing stays Floor-1
  (human via native composers) exactly as in production.
- Approval here is recorded to a local file; wiring it into the production ledger is part
  of go-live (see docs/go-live-checklist.md).

## Send a link instead of a file (`--publish`, GitHub)
Publish the calendar to GitHub and have Telegram send a **link** that opens the rendered
calendar in a browser (no download). The link is stable per month, so a revised calendar
updates in place.

One-time setup:
1. Create (or pick) a GitHub repo and enable **Pages** (Settings → Pages → deploy from a
   branch, e.g. `main` / root).
2. Create a Personal Access Token with `repo` (contents write) scope.
3. Set env:
```bash
export GITHUB_REPO="owner/name"
export GITHUB_TOKEN="ghp_..."
# optional: GITHUB_BRANCH=main  GITHUB_PATH_PREFIX=calendars
#           GITHUB_PAGES_BASE=https://owner.github.io/name
```
Then run with `--publish`:
```bash
python pilot/run.py --month 2026-08 --send --await --sdk --publish
```
The group gets a message with the per-platform counts, the calendar **link**, and the
Approve / Request-changes buttons. If publishing fails (or the env isn't set), it falls
back to sending the HTML file.

Notes: a public repo makes the calendar public at an unguessable-ish URL (fine for most
internal calendars; use the go-live server if you need access control). GitHub Pages can
take ~1 minute to deploy on the first publish, so a brand-new link may 404 briefly.
