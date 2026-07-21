"""local/telegram_send.py — post this run's fast-lane card to REAL Telegram and capture the tap.

The one end-to-end proof for local mode: a fast-lane card is posted into the real group with Approve /
Request-changes buttons; the tap is long-polled; the tap mutates the REAL ledger row (approvals.approve
/ reject), exactly as the web Fast lane does. Telegram is a client, not a second inbox — both surfaces
mutate the same content_item (surfaces/fastlane.act).

Credentials come from a local .env (never hardcoded, never committed):
    TELEGRAM_BOT_TOKEN=...
    TELEGRAM_GROUP_CHAT_ID=...

Usage:
    python local/telegram_send.py            # REAL: post the fast-lane card, wait ~10 min for a tap
    python local/telegram_send.py --brief     # REAL: send this run's research brief as a PDF document
    python local/telegram_send.py --demo      # OFFLINE: scripted approve tap, no network, no creds
    python local/telegram_send.py --brief --demo   # OFFLINE: render the PDF + record the upload, no network

--demo proves the logic with InMemoryTelegramTransport (no bot token, no network). The REAL sends need
your TELEGRAM_BOT_TOKEN / TELEGRAM_GROUP_CHAT_ID.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "local"))
for sub in ("surfaces", "crew", "console", "dashboard", "scanner", "tests/fakes", "tests/fixtures", "db"):
    sys.path.insert(0, str(ROOT / sub))

import demo_ledger
import brief_pdf                                      # local/brief_pdf.py
import events_digest                                 # local/events_digest.py (LOCAL-RUN scaffolding)
import fastlane as fastlane_mod                      # surfaces/fastlane.py
from telegram import (                               # surfaces/telegram.py
    TelegramClient, RealTelegramTransport, InMemoryTelegramTransport, APPROVE, CHANGES,
)


def _parse(path: Path, out: dict) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip().strip('"').strip("'")
        if v and k.strip() not in out:
            out[k.strip()] = v


def load_env(root: Path) -> dict[str, str]:
    """Read .env first (private, gitignored); fall back to .env.example so a filled-in example works."""
    out: dict[str, str] = {}
    _parse(root / ".env", out)
    _parse(root / ".env.example", out)
    return out


def card_message(led, cid: str) -> str:
    it = led.content_item[cid]
    scan = next((s for s in led.scan_item if s["id"] == it.get("origin_scan_id")), {})
    draft = it.get("copy") or "The clinic keeps registering patients through the outage and syncs when back online."
    return (
        "🟡 DEMO fast-lane card — Plural crew (local test run)\n\n"
        f"Someone said:\n“{scan.get('raw', '(demo signal)')}”\n\n"
        f"Our draft reply ({it.get('audience', 'trade')}):\n“{draft}”\n\n"
        f"Item {cid} · gate: {it.get('gate_state', '?')}\n\n"
        "Tap ✅ Approve to log the first approval on the ledger, or ✏️ Request changes to send it back."
    )


def _client(demo: bool, what: str, updates=None):
    """A TelegramClient on the real transport (creds from .env/.env.example) or the in-memory one."""
    if demo:
        return TelegramClient("demo-chat", InMemoryTelegramTransport(updates or [])), True
    env = load_env(ROOT)
    token, chat = env.get("TELEGRAM_BOT_TOKEN"), env.get("TELEGRAM_GROUP_CHAT_ID")
    if not token or not chat:
        print("Missing TELEGRAM_BOT_TOKEN / TELEGRAM_GROUP_CHAT_ID.\n"
              "Copy .env.example to .env and fill them in, or run with --demo.")
        return None, False
    print(f"[real] sending {what} to Telegram chat {chat} …")
    return TelegramClient(chat, RealTelegramTransport(token)), False


def _suggestions_from_ledger(led) -> list[dict]:
    """The 'Things Plural should do this week' cards — the REAL suggestions this run's Researcher
    produced. The researcher.Brief dataclass does not carry the suggestions, so they come from the
    ledger (led.suggestion), joined to their planned content_item for the day/product/gate tags."""
    ci_by_sugg = {it.get("suggestion_id"): it for it in led.content_item.values() if it.get("suggestion_id")}
    out = []
    for s in led.suggestion:
        if s.get("status") != "proposed":            # only the accepted suggestions are the deliverable
            continue
        ci = ci_by_sugg.get(s["id"], {})
        headline = (ci.get("angle") or s.get("observation") or "").strip()
        headline = headline[:1].upper() + headline[1:]
        pillar = brief_pdf.PILLAR_LABEL.get(s.get("pillar"), s.get("pillar") or "")
        tags = [t for t in [s.get("audience"), pillar, ci.get("scheduled_label") or s.get("why_now")] if t]
        flags = []
        if ci.get("product_id") or ci.get("customer_id"):
            flags.append("needs guardian sign-off")   # it names a product/customer, so the claim is checked
        out.append({"headline": headline, "why": s.get("so_what", ""), "tags": tags, "flags": flags})
    return out


def send_brief(demo: bool) -> int:
    """Make a REAL Researcher call (full researcher.md + web tools), render the resulting brief to a
    PDF, and send it as a Telegram document. There is no fabricated brief — if the real call cannot
    run, we stop and say so rather than send a fake."""
    led, summary = demo_ledger.build()
    brief = demo_ledger.research_brief(led)           # REAL model call: web research -> Brief with sources
    if brief is None:
        print("No brief produced (the real research call was unavailable). Nothing sent.")
        return 1
    cited = sum(1 for sec in (brief.sector_movement, brief.competitor_watch, brief.lessons_other_markets,
                              brief.tactics_worth_stealing, brief.what_people_ask) for f in sec if f.source)
    print(f"Brief returned: sector={len(brief.sector_movement)} competitor={len(brief.competitor_watch)} "
          f"lessons={len(brief.lessons_other_markets)} tactics={len(brief.tactics_worth_stealing)} "
          f"asks={len(brief.what_people_ask)} disagreements={len(brief.disagreements)} | {cited} carry a source URL")
    suggestions = _suggestions_from_ledger(led)        # the demo weekly calendar (Editor), clearly labelled in the PDF
    events = events_digest.scout_event_digest()        # LOCAL-RUN only: Scout's real gate/sort, merged for testing
    out = Path(tempfile.gettempdir()) / "plural_weekly_brief_DEMO.pdf"
    path = brief_pdf.render_brief_pdf(brief, suggestions, events, out)
    print(f"Rendered brief PDF: {path}  ({len(suggestions)} demo calendar cards, {len(events)} events)")

    client, is_demo = _client(demo, "the weekly research brief (PDF)")
    if client is None:
        return 2
    caption = (f"🟡 DEMO — Plural crew weekly research brief (week of {brief.week_start}).\n"
               "The Researcher's full document: sector movement, competitor watch, lessons, tactics, "
               "what people ask, and disagreements named but not settled.")
    mid = client.send_document(path, caption=caption)
    if is_demo:
        up = client.t.uploads[-1]
        print(f"[demo] recorded upload: method={up[0]}, file={Path(up[2]).name}, caption set={'caption' in up[1]}")
    print(f"Brief sent as a document (message id {mid}).")
    return 0


def run(demo: bool) -> int:
    led, summary = demo_ledger.build()
    cid = summary.get("fastlane_content_item")
    if not cid:
        print("No fast-lane card in this run; nothing to post.")
        return 1
    before = led.content_item[cid].get("state")

    updates = [{"update_id": 1, "callback_query": {"id": "cq1", "data": APPROVE, "from": {"username": "dare"}}}]
    client, _ = _client(demo, f"fast-lane card {cid}", updates)
    if client is None:
        return 2
    if demo:
        print("[demo] posting to InMemoryTelegramTransport (no network)…")

    client.send_message(card_message(led, cid), approval=True)
    print("Card posted. Waiting for a tap (Approve / Request changes)…")
    decision = client.await_decision(timeout_s=15 if demo else 600, poll_s=1 if demo else 3)

    if decision == APPROVE:
        result = fastlane_mod.act(led, cid, "approve", by="@dare", surface="telegram", actor_role="first")
        print(f"✅ Approve tapped → ledger: {result} (first approval logged; still needs the second approver)")
    elif decision == CHANGES:
        result = fastlane_mod.act(led, cid, "reject", by="@dare", surface="telegram")
        print(f"✏️ Request changes tapped → ledger: {result}")
    else:
        print("⏱️  No tap before timeout; ledger unchanged.")
        return 3

    after = led.content_item[cid].get("state")
    approvals = led.approvals_for(cid)
    print(f"\nLedger row {cid}: state {before!r} → {after!r}; approvals now: {approvals}")
    print("Same content_item the web Fast lane mutates — one row, two surfaces.")
    return 0


if __name__ == "__main__":
    _demo = "--demo" in sys.argv
    if "--brief" in sys.argv:
        raise SystemExit(send_brief(_demo))
    raise SystemExit(run(_demo))
