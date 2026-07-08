"""pilot/run.py — the local pre-go-live pilot.

One command on your laptop: the agent generates a market-research brief and a
monthly content calendar, saves them locally (no Postgres needed), pushes both to
Telegram as documents, and asks for approval with inline buttons — then records the
decision. Model access is the same seam as production (ANTHROPIC_BASE_URL); point it
at Anthropic directly or a local gateway.

  # dry run (no network: mock model + in-memory Telegram, auto-approves)
  python pilot/run.py --month 2026-08 --dry-run --await

  # real run (needs env: ANTHROPIC_BASE_URL, ANTHROPIC_API_KEY,
  #           TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID)
  python pilot/run.py --month 2026-08 --send --await
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("pilot", "crew", "scanner", "surfaces", "db"):
    sys.path.insert(0, str(ROOT / sub))

import content_calendar as cal        # pilot/content_calendar.py
import post_visual
import publish as publish_mod
import research as research_mod
import research_pdf
from agent_io import PilotStore
from model import ModelClient, MockTransport
from model_sdk import AgentSDKClient
from no_go import NoGoScreen
from telegram import InMemoryTelegramTransport, RealTelegramTransport, TelegramClient

import brand as brandcfg
BRAND = brandcfg.NAME
ASSETS_LOGO = ROOT / "pilot" / "assets" / "plural_logo.png"
MAX_REVISION_ROUNDS = 3
DEFAULT_FOCUS = ["clinic downtime resilience", "record accuracy",
                 "claims / HMO interoperability", "onboarding speed"]
MONTHS = ["", "January", "February", "March", "April", "May", "June",
          "July", "August", "September", "October", "November", "December"]


def load_context():
    """Brand voice + competitors from the canon (falls back to sane defaults)."""
    voice_p = ROOT / "canon" / "voice.md"
    voice = voice_p.read_text()[:1500] if voice_p.exists() else "Clear, practical, evidence-led."
    competitors = list(brandcfg.COMPETITORS) or ["Helium Health", "Reliance HMO", "LifeBank"]
    try:
        import yaml
        s = yaml.safe_load((ROOT / "scanner" / "sources.yaml").read_text())
        competitors = (s.get("settings", {}) or {}).get("competitors", competitors)
    except Exception:
        pass
    return BRAND, competitors, voice


def build_model_client(dry_run: bool, use_sdk: bool = False) -> ModelClient:
    if dry_run:
        return _mock_client()
    if use_sdk:
        # ANTHROPIC_API_KEY silently overrides subscription auth — drop it so the
        # Agent SDK uses your Pro/Max plan (the monthly Agent SDK credit).
        if os.environ.pop("ANTHROPIC_API_KEY", None):
            print("[pilot] --sdk: unset ANTHROPIC_API_KEY for this run so your "
                  "subscription is used (not pay-as-you-go API credits).")
        return AgentSDKClient()
    return ModelClient()              # real Messages API transport, env-configured


_RESEARCH_JSON = ('{"executive_summary":"Nigeria\'s clinic-software market is consolidating around a few '
                  'well-funded incumbents while power/connectivity instability and NHIA claims-readiness '
                  'remain the decisive buying factors. Plural\'s clearest wedge this month is offline-first '
                  'resilience and claims interoperability for under-digitised small-to-mid clinics.",'
                  '"competitor_watch":["Helium Health expanded clinic onboarding"],'
                  '"sector_signals":["NHIA coverage widening for primary care"],'
                  '"opportunities":["Offline-first resilience messaging for clinics"],'
                  '"risks":["Price-led competition on EHR"],'
                  '"trends":["#DigitalHealthNG gaining traction","telemedicine access debate"],'
                  '"fintech_health_finance":["Embedded finance for clinic equipment leasing rising"],'
                  '"social_media_intelligence":["Short-form clinician explainers outperform on X"],'
                  '"global_healthtech_trends":["Ambient AI scribing scaling in the US and UK"],'
                  '"recommended_focus":["clinic downtime resilience","record accuracy","onboarding speed"],'
                  '"stats":[{"value":"\u20a6XXbn","label":"digital-health market"},'
                  '{"value":"40,000+","label":"health facilities"},'
                  '{"value":"~10%","label":"insured (NHIA)"},'
                  '{"value":"<30%","label":"clinics digitised"}],'
                  '"events":[{"type":"EXHIBIT","name":"Nigeria Health ICT Summit","when":"12 Sep · Lagos",'
                  '"why":"High clinic decision-maker footfall."},'
                  '{"type":"SPEAK","name":"Africa Health-Tech Forum","when":"25 Sep · Abuja",'
                  '"why":"Panel on offline-first EHR."}]}')


def _week_json(clinical: bool) -> str:
    clean = ('{"pillar":"Reliability & uptime",'
             '"topic":"How offline-first keeps clinics running through downtime",'
             '"format":"carousel","hook":"The power went out at 11am - did your records go with it?",'
             '"caption":"When the grid drops mid-clinic, NeoEHR keeps registering patients locally and '
             'syncs the moment you are back online.","hashtags":"#DigitalHealth #ClinicOps"}')
    items = [clean] * 40
    if clinical:
        items[1] = ('{"pillar":"bad","topic":"What dosage of insulin should patients take",'
                    '"format":"text","hook":"Ask us for dosing advice",'
                    '"caption":"Tell us the dosage and we will advise.","hashtags":""}')
    return "[" + ",".join(items) + "]"


def _mock_client() -> ModelClient:
    """Dry-run model: research first, then one array per weekly chunk (first week
    carries a clinical slot to prove the no-go screen drops it)."""
    n = {"i": 0}

    def transport(url, headers, body):
        n["i"] += 1
        if n["i"] == 1:
            return MockTransport.text(_RESEARCH_JSON)
        return MockTransport.text(_week_json(clinical=(n["i"] == 2)))
    return ModelClient(transport=transport)


def build_telegram(dry_run: bool, auto_approve: bool) -> TelegramClient:
    if not dry_run:
        token = os.environ["TELEGRAM_BOT_TOKEN"]
        # send to a GROUP if TELEGRAM_GROUP_CHAT_ID is set (group ids are usually
        # negative, e.g. -1001234567890); else fall back to the personal chat id.
        chat = os.environ.get("TELEGRAM_GROUP_CHAT_ID") or os.environ["TELEGRAM_CHAT_ID"]
        return TelegramClient(str(chat), RealTelegramTransport(token))
    updates = ([{"update_id": 1, "callback_query": {"id": "cq1", "data": "approve"}}]
               if auto_approve else [])
    return TelegramClient("DRY", InMemoryTelegramTransport(updates))


def run_pilot(*, year: int, month: int, client: ModelClient, telegram: TelegramClient,
              store: PilotStore, screen, brand: str, competitors: list[str], voice: str,
              await_decision: bool, scanned_headlines=None, export_pngs: bool = False,
              publish_calendar=None) -> dict:
    month_label = f"{MONTHS[month]} {year}"

    # ── research (resilient: fall back to default focus if it can't be generated) ──
    research_pdf_path = None
    try:
        research = research_mod.generate_research(
            client, brand=brand, competitors=competitors, month_label=month_label,
            scanned_headlines=scanned_headlines)
        focus = research.recommended_focus or DEFAULT_FOCUS
        research_pdf_path = research_pdf.render_research_pdf(
            research, store.dir / "research.pdf", brand=brand, date_label=month_label,
            logo_path=None)   # let it use the white logo on the dark band
    except Exception as exc:   # noqa: BLE001
        print(f"[research] failed ({exc.__class__.__name__}); using default focus themes")
        focus = DEFAULT_FOCUS

    entries, flagged = cal.generate_calendar(
        client, brand=brand, year=year, month=month, voice=voice,
        focus_themes=focus, screen=screen)

    # research brief as a PDF (informational — not for approval)
    if research_pdf_path:
        telegram.send_document(research_pdf_path, caption=f"{brand} — market brief · {month_label}")
    else:
        telegram.send_message(f"{brand} — market brief unavailable this run; proceeding with default focus.")

    if not entries:
        telegram.send_message(
            f"{brand} — {month_label}: the calendar couldn't be generated this run. Please re-run.")
        return {"month": month_label, "posts": 0, "flagged": len(flagged),
                "research": research_pdf_path, "calendar_html": None, "xlsx": None, "decision": None}

    def _send_calendar(entries, flagged):
        html = cal.render_html(entries, store.dir / "calendar.html", brand=brand,
                               month_label=month_label,
                               logo_path=str(ASSETS_LOGO) if ASSETS_LOGO.exists() else None)
        xlsx = cal.render_xlsx(entries, store.dir / "calendar.xlsx", brand=brand,
                               month_label=month_label)   # local working copy (not sent)
        logo = str(ASSETS_LOGO) if ASSETS_LOGO.exists() else None
        post_visual.render_gallery(entries, store.dir / "visuals.html", brand=brand, logo_path=logo)
        if export_pngs:
            n = post_visual.export_pngs(entries, store.dir / "visuals", brand=brand, logo_path=logo)
            print(f"[visuals] exported {n} PNG tile(s)" if n else
                  "[visuals] no PNG renderer (wkhtmltoimage) found — HTML tiles only")
        counts = cal.platform_counts(entries)
        breakdown = " · ".join(f"{cal.PLATFORM_LABEL[p]} {counts[p]}" for p in cal.PLATFORM_LABEL)
        summary = (f"{brand} — {month_label} content calendar · {len(entries)} posts\n{breakdown}"
                   + (f"\n{len(flagged)} dropped by the no-go screen" if flagged else ""))
        url = publish_calendar(html, f"{year}-{month:02d}.html") if publish_calendar else None
        if url:
            telegram.send_message(f"{summary}\n\nOpen the calendar: {url}\n"
                                  "Approve or request changes below.", approval=True)
        else:
            telegram.send_document(html, caption=f"{summary}\nOpen the HTML to review, then "
                                   "approve or request changes below.", approval=True)
        return html, xlsx

    html_path, xlsx_path = _send_calendar(entries, flagged)

    decision, rounds = None, 0
    if await_decision:
        while True:
            decision = telegram.await_decision(timeout_s=600, poll_s=3)
            if decision != "changes":
                break                                   # approve, or None on timeout
            rounds += 1
            if rounds > MAX_REVISION_ROUNDS:
                telegram.send_message(f"Reached {MAX_REVISION_ROUNDS} revision rounds — re-run when ready.")
                decision = "changes_exhausted"
                break
            telegram.send_message("✏️ What would you like to change? Reply to this chat with your notes "
                                  "(e.g. 'shorter captions', 'more on claims', 'fewer X posts').")
            notes = telegram.await_text_reply(timeout_s=900, poll_s=3)
            if not notes:
                telegram.send_message("No changes received (timed out) — keeping the current plan.")
                decision = "timeout"
                break
            telegram.send_message(f"Revising the calendar with your notes (round {rounds})…")
            entries, flagged = cal.generate_calendar(
                client, brand=brand, year=year, month=month, voice=voice,
                focus_themes=focus, screen=screen, revision_notes=notes)
            if not entries:
                telegram.send_message("Couldn't regenerate with those changes — please re-run.")
                decision = "revise_failed"
                break
            html_path, xlsx_path = _send_calendar(entries, flagged)   # re-send updated HTML + buttons
        store.record_decision({"month": month_label, "posts": len(entries), "flagged": len(flagged),
                               "decision": decision or "timeout", "revision_rounds": rounds})

    return {"month": month_label, "posts": len(entries), "flagged": len(flagged),
            "research": research_pdf_path, "calendar_html": html_path, "xlsx": xlsx_path,
            "revision_rounds": rounds, "decision": decision}


def _next_month() -> tuple[int, int]:
    t = date.today()
    return (t.year + 1, 1) if t.month == 12 else (t.year, t.month + 1)


def main() -> int:
    ap = argparse.ArgumentParser(description="Plural marketing crew — local monthly pilot")
    ap.add_argument("--month", help="YYYY-MM (default: next month)")
    ap.add_argument("--dry-run", action="store_true", help="mock model + in-memory Telegram, no network")
    ap.add_argument("--send", action="store_true", help="send to real Telegram (needs tokens)")
    ap.add_argument("--sdk", action="store_true",
                    help="use your Claude subscription via the Agent SDK (not the pay-as-you-go API key)")
    ap.add_argument("--visuals-png", dest="visuals_png", action="store_true",
                    help="also rasterise the post visuals to PNG (needs wkhtmltoimage)")
    ap.add_argument("--publish", action="store_true",
                    help="publish the calendar to GitHub and send a link instead of a file "
                         "(needs GITHUB_REPO + GITHUB_TOKEN)")
    ap.add_argument("--await", dest="await_", action="store_true", help="wait for the approval tap")
    ap.add_argument("--out", default=str(ROOT / "local_out"), help="output folder")
    a = ap.parse_args()

    if a.month:
        year, month = int(a.month[:4]), int(a.month[5:7])
    else:
        year, month = _next_month()

    brand, competitors, voice = load_context()
    client = build_model_client(a.dry_run, use_sdk=a.sdk)
    telegram = build_telegram(a.dry_run or not a.send, auto_approve=a.dry_run and a.await_)
    store = PilotStore(a.out)
    screen = NoGoScreen.load(competitors=competitors)

    publisher = None
    if a.publish:
        publisher = publish_mod.build_publisher_from_env()
        if publisher is None:
            print("[publish] GITHUB_REPO / GITHUB_TOKEN not set — sending the file instead")

    summary = run_pilot(year=year, month=month, client=client, telegram=telegram, store=store,
                        screen=screen, brand=brand, competitors=competitors, voice=voice,
                        await_decision=a.await_, export_pngs=a.visuals_png, publish_calendar=publisher)
    print(f"[pilot] {summary['month']}: {summary['posts']} posts "
          f"({summary['flagged']} screened out) · decision={summary['decision']}")
    print(f"[pilot] artifacts in {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
