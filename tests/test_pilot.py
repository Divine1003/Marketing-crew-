#!/usr/bin/env python3
"""tests/test_pilot.py — local pilot offline acceptance (no network, no DB).

Covers research-as-Telegram-message, week-by-week calendar generation with PDF +
Excel outputs, the no-go screen, RESILIENCE (a failed week is skipped, junk never
crashes), Telegram send/approval, group chat, the Agent SDK path, and the full run.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("pilot", "crew", "scanner", "surfaces", "db"):
    sys.path.insert(0, str(ROOT / sub))

import content_calendar as cal
import research as research_mod
import run as pilot_run
from agent_io import PilotStore, parse_json
from model import ModelClient, MockTransport
from model_sdk import AgentSDKClient
from no_go import NoGoScreen
from telegram import InMemoryTelegramTransport, TelegramClient

PASS = FAIL = 0
SCREEN = NoGoScreen.load(competitors=["Helium Health", "Reliance HMO", "LifeBank"])
RESEARCH_JSON = json.dumps({
    "executive_summary": "Consolidation around funded incumbents; offline-first and claims are the wedge.",
    "competitor_watch": ["Helium Health expanded onboarding"], "sector_signals": ["NHIA widening"],
    "opportunities": ["offline-first messaging"], "risks": ["price competition"],
    "trends": ["#DigitalHealthNG rising", "telemedicine debate"],
    "fintech_health_finance": ["clinic equipment leasing finance"],
    "social_media_intelligence": ["short clinician explainers win on X"],
    "global_healthtech_trends": ["ambient AI scribing scaling abroad"],
    "recommended_focus": ["downtime resilience", "record accuracy"],
    "stats": [{"value": "₦XXbn", "label": "market"}, {"value": "40,000+", "label": "facilities"}],
    "events": [{"type": "EXHIBIT", "name": "Health ICT Summit", "when": "12 Sep · Lagos",
                "why": "clinic decision-makers"}]})


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print(f"  ok    {name}")
    else:
        FAIL += 1; print(f"  FAIL  {name}  {detail}")


def client_with(*json_texts) -> ModelClient:
    return ModelClient(transport=MockTransport([MockTransport.text(t) for t in json_texts]))


def week_array(clinical: bool = False, n: int = 40) -> str:
    clean = {"pillar": "Reliability", "topic": "Offline-first keeps clinics running",
             "format": "carousel", "hook": "Downtime shouldn't mean lost records.",
             "caption": "NeoEHR keeps registering patients when the power drops and syncs later.",
             "hashtags": "#DigitalHealth #ClinicOps"}
    arr = [dict(clean) for _ in range(n)]
    if clinical:
        arr[1] = {"pillar": "bad", "topic": "What dosage of insulin should patients take",
                  "format": "text", "hook": "ask us for dosing advice",
                  "caption": "tell us the dosage and we will advise", "hashtags": ""}
    return json.dumps(arr)


def chunked_client(first_clinical: bool = False) -> ModelClient:
    """Returns a fresh week array per call (chunked generation makes one call/week)."""
    calls = {"i": 0}

    def transport(url, headers, body):
        calls["i"] += 1
        return MockTransport.text(week_array(clinical=(first_clinical and calls["i"] == 1)))
    return ModelClient(transport=transport)


def junk_client() -> ModelClient:
    def transport(url, headers, body):
        return MockTransport.text("this is not json at all")
    return ModelClient(transport=transport)


# ── agent_io ─────────────────────────────────────────────────────────────────
def test_brand_config():
    import brand as brandcfg
    import prompt_loader
    names = brandcfg.product_names()
    check("brand: name from config", brandcfg.NAME == "Plural Health")
    check("brand: suite = NeoEHR/NeoInsure/NeoPharmacy/myNeo Health, no Neo PrimaryCare",
          {"NeoEHR", "NeoInsure", "NeoPharmacy", "myNeo Health"} <= set(names)
          and "Neo PrimaryCare" not in names, str(names))
    check("brand: NeoPharmacy is beta", brandcfg.beta_names() == ["NeoPharmacy"])
    check("brand: personas present", "Chief Medical Officers" in brandcfg.personas_line())
    sysp = prompt_loader.render("research.system.md", brand="Plural Health",
                                products=brandcfg.products_line(), competitors="X")
    check("brand: research prompt lists every product", all(n in sysp for n in names))
    calp = prompt_loader.render("calendar.system.md", brand="Plural Health",
                                products=brandcfg.products_line(), personas=brandcfg.personas_line(),
                                voice="v", positioning="p")
    check("brand: calendar guardrails (beta / enrolment-only / no PrimaryCare / testimonials)",
          all(x in calp for x in ["ACTIVE FREE BETA", "ENROLMENT ONLY",
                                  "Neo PrimaryCare does NOT exist", "TESTIMONIALS"]))
    check("brand: calendar prompt targets personas", "Chief Medical Officers" in calp)
    block = brandcfg.competitors_block()
    check("brand: competitors grouped across product lines",
          "EHR & hospital" in block and "Insurance" in block and "Curacel" in brandcfg.competitors_flat())


def test_prompt_loader():
    import prompt_loader
    for f in ("research.system.md", "research.user.md", "calendar.system.md", "calendar.user.md"):
        check(f"prompts: {f} present", (prompt_loader.PROMPTS_DIR / f).exists())
    out = prompt_loader.render("calendar.system.md", brand="Plural Health", voice="v", positioning="p")
    check("prompts: placeholders filled", "Plural Health" in out and "{{brand}}" not in out)
    check("prompts: JSON braces preserved + rule kept", '"topic"' in out and "HARD RULE" in out)


def test_parse_json():
    check("parse_json: strips fences", parse_json('```json\n{"a":1}\n```') == {"a": 1})
    check("parse_json: skips preamble", parse_json("Sure!\n[1,2]") == [1, 2])
    check("parse_json: tolerates trailing prose", parse_json('{"a":1}\n\nHope that helps!') == {"a": 1})


def test_complete_json_retry():
    from agent_io import complete_json
    c = client_with("Here is the brief:", '{"recommended_focus":["a"]}')   # prose then JSON
    check("complete_json: retries past a non-JSON reply",
          complete_json(c, role="scan", system="s", user="u") == {"recommended_focus": ["a"]})
    c2 = client_with("nope", "still nope")
    try:
        complete_json(c2, role="scan", system="s", user="u"); ok = False
    except RuntimeError:
        ok = True
    check("complete_json: clear error after retry fails (no traceback leak)", ok)


# ── research as a native Telegram message ────────────────────────────────────
def test_research_telegram():
    r = research_mod.generate_research(client_with(RESEARCH_JSON), brand="Plural Health",
                                       competitors=["Helium Health"], month_label="August 2026")
    check("research: stats + events parsed", len(r.stats) == 2 and len(r.events) == 1)
    check("research: executive summary parsed", r.summary.startswith("Consolidation"))
    check("research: trends + new sections parsed",
          len(r.trends) == 2 and r.fintech_health_finance and r.social_media_intelligence
          and r.global_healthtech_trends)
    msgs = research_mod.render_telegram(r, brand="Plural Health")
    joined = "\n".join(msgs)
    check("research: renamed sections bold",
          all(f"<b>{s}</b>" in joined for s in
              ["Competitive Landscape", "Key Trends", "Opportunities", "Risks", "Recommended Focus Themes"]))
    check("research: bullets, no raw markdown", "• " in joined and "**" not in joined and "##" not in joined)


def test_research_pdf():
    import research_pdf
    r = research_mod.generate_research(client_with(RESEARCH_JSON), brand="Plural Health",
                                       competitors=["Helium Health"], month_label="August 2026")
    with tempfile.TemporaryDirectory() as d:
        path = research_pdf.render_research_pdf(r, Path(d) / "research.pdf",
                                                brand="Plural Health", date_label="August 2026")
        data = Path(path).read_bytes()
        check("research pdf: real one-page PDF written", data[:5] == b"%PDF-" and len(data) > 3000)
        from pypdf import PdfReader
        check("research pdf: renders on 1-2 pages", 1 <= len(PdfReader(path).pages) <= 2)


# ── calendar: chunked generation, fields, screen, resilience ─────────────────
def test_pillar_slots():
    from datetime import date
    slots = cal.pillar_slots(2026, 8)
    names = {p["name"] for p in cal.CONTENT_PILLARS}
    check("slots: weekday dates only", all(date.fromisoformat(d).weekday() < 5 for d, _, _ in slots))
    check("slots: platforms valid", {p for _, p, _ in slots} <= set(cal.LINK_PLACEMENT))
    check("slots: pillars from the guide", {pil for _, _, pil in slots} <= names)
    check("slots: reasonable monthly volume", 15 < len(slots) < 60, str(len(slots)))


def test_cadence_slots():
    from collections import Counter
    from datetime import date
    slots = cal.cadence_slots(2026, 8)
    check("cadence: weekday dates only", all(date.fromisoformat(d).weekday() < 5 for d, _, _ in slots))
    li_by_day = Counter(d for d, p, _ in slots if p == "linkedin")
    check("cadence: LinkedIn capped at 1/day", all(c <= 1 for c in li_by_day.values()))
    per = Counter(p for _, p, _ in slots)
    check("cadence: all four platforms present", set(per) == {"linkedin", "x", "instagram", "facebook"})
    check("cadence: X is the highest-volume channel", per["x"] >= per["linkedin"], str(dict(per)))
    check("cadence: pillars tag every slot from the guide",
          {pil for _, _, pil in slots} <= {p["name"] for p in cal.CONTENT_PILLARS})


def test_calendar_fields_and_screen():
    slots = cal.cadence_slots(2026, 8)
    entries, flagged = cal.generate_calendar(chunked_client(first_clinical=True), brand="Plural Health",
                                             year=2026, month=8, voice="v", focus_themes=["x"], screen=SCREEN)
    check("calendar: clinical slot dropped by no-go screen", len(flagged) == 1, str(len(flagged)))
    check("calendar: entries = slots minus screened", len(entries) == len(slots) - 1)
    e = entries[0]
    check("calendar: entry carries caption + hashtags + status",
          e.caption and e.hashtags.startswith("#") and e.status == "Draft")
    lp = {x.platform: x.link_placement for x in entries}
    check("calendar: link placement derived per platform",
          lp.get("x") == "First comment" and lp.get("instagram") == "Bio" and lp.get("facebook") == "Body")


def test_calendar_resilience():
    slots = cal.cadence_slots(2026, 8)
    # junk from the model every time -> every week fails after retry -> skipped, no crash
    entries, flagged = cal.generate_calendar(junk_client(), brand="Plural Health", year=2026,
                                             month=8, voice="v", focus_themes=["x"], screen=SCREEN)
    check("resilience: all-junk model yields no entries, no exception", entries == [] and flagged == [])
    # one bad week, rest fine -> partial calendar, still no crash
    calls = {"i": 0}

    def transport(url, headers, body):
        calls["i"] += 1
        return MockTransport.text("garbage" if calls["i"] <= 2 else week_array())
    partial = cal.generate_calendar(ModelClient(transport=transport), brand="Plural Health", year=2026,
                                    month=8, voice="v", focus_themes=["x"], screen=SCREEN)[0]
    check("resilience: one failed week skipped, others kept", 0 < len(partial) < len(slots), str(len(partial)))


def test_render_xlsx():
    entries, _ = cal.generate_calendar(chunked_client(), brand="Plural Health", year=2026,
                                       month=8, voice="v", focus_themes=["x"], screen=SCREEN)
    with tempfile.TemporaryDirectory() as d:
        path = cal.render_xlsx(entries, Path(d) / "calendar.xlsx")
        from openpyxl import load_workbook
        ws = load_workbook(path).active
        check("xlsx: 10-column working-copy header", [c.value for c in ws[1]] == cal.XLSX_COLUMNS)
        check("xlsx: one row per entry", ws.max_row == len(entries) + 1)


def test_render_html():
    entries, _ = cal.generate_calendar(chunked_client(), brand="Plural Health", year=2026,
                                       month=8, voice="v", focus_themes=["x"], screen=SCREEN)
    with tempfile.TemporaryDirectory() as d:
        path = cal.render_html(entries, Path(d) / "calendar.html", brand="Plural Health",
                               month_label="August 2026")
        html = Path(path).read_text(encoding="utf-8")
        counts = cal.platform_counts(entries)
        check("html: full HTML doc titled Content Calendar",
              html.startswith("<!doctype html") and "Content Calendar" in html)
        check("html: per-platform post counts present",
              all(cal.PLATFORM_LABEL[p] in html for p in cal.PLATFORM_LABEL)
              and str(sum(counts.values())) in html)
        check("html: counts sum to entries", sum(counts.values()) == len(entries))
        check("html: a post caption is rendered", entries[0].caption.split()[0] in html)


def test_link_placement_map():
    check("link map matches locked rule",
          cal.LINK_PLACEMENT == {"linkedin": "First comment", "x": "First comment",
                                 "instagram": "Bio", "facebook": "Body"})


def test_post_visuals():
    import post_visual
    entries, _ = cal.generate_calendar(chunked_client(), brand="Plural Health", year=2026,
                                       month=8, voice="v", focus_themes=["x"], screen=SCREEN)
    with tempfile.TemporaryDirectory() as d:
        path = post_visual.render_gallery(entries, Path(d) / "visuals.html", brand="Plural Health")
        html = Path(path).read_text(encoding="utf-8")
        check("visuals: one tile per post", html.count('class="thumb"') == len(entries))
        check("visuals: brand colour + rotating variants",
              "#0B0C7D" in html and 'class="tile v0"' in html and 'class="tile v1"' in html)
        check("visuals: post hook rendered on the tile", entries[0].hook.split()[0] in html)


def test_post_visuals_png_optional():
    import post_visual
    entries, _ = cal.generate_calendar(chunked_client(), brand="Plural Health", year=2026,
                                       month=8, voice="v", focus_themes=["x"], screen=SCREEN)
    two = entries[:2]
    with tempfile.TemporaryDirectory() as d:
        n = post_visual.export_pngs(two, Path(d) / "v", brand="Plural Health")
        if shutil.which("wkhtmltoimage"):
            check("visuals png: rasterised when a renderer is present",
                  n == 2 and (Path(d) / "v" / f"01_{two[0].platform}.png").exists())
        else:
            check("visuals png: gracefully skips (0) without a renderer", n == 0)


# ── telegram ─────────────────────────────────────────────────────────────────
def test_telegram_flow():
    tt = InMemoryTelegramTransport([{"update_id": 1, "callback_query": {"id": "c", "data": "approve"}}])
    c = TelegramClient("CHAT", tt)
    c.send_message("<b>hi</b>", parse_mode="HTML")
    check("telegram: parse_mode carried", tt.calls[0][1].get("parse_mode") == "HTML")
    with tempfile.NamedTemporaryFile("w", suffix=".pdf", delete=False) as fh:
        fh.write("%PDF-1.4"); doc = fh.name
    c.send_document(doc, caption="calendar", approval=True)
    up = tt.uploads[0]
    check("telegram: approval buttons on the document",
          up[0] == "sendDocument" and "reply_markup" in up[1] and "approve" in up[1]["reply_markup"])
    check("telegram: await returns decision", c.await_decision(timeout_s=5, poll_s=1) == "approve")


def test_group_chat_support():
    saved = {k: os.environ.get(k) for k in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "TELEGRAM_GROUP_CHAT_ID")}
    try:
        os.environ.update({"TELEGRAM_BOT_TOKEN": "tok", "TELEGRAM_CHAT_ID": "111",
                           "TELEGRAM_GROUP_CHAT_ID": "-1001234567890"})
        check("group: group id used when set",
              pilot_run.build_telegram(False, False).chat_id == "-1001234567890")
        del os.environ["TELEGRAM_GROUP_CHAT_ID"]
        check("group: falls back to personal chat id",
              pilot_run.build_telegram(False, False).chat_id == "111")
    finally:
        for k, v in saved.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


# ── full run ─────────────────────────────────────────────────────────────────
def test_run_pilot_end_to_end():
    client = pilot_run.build_model_client(dry_run=True)
    telegram = pilot_run.build_telegram(dry_run=True, auto_approve=True)
    with tempfile.TemporaryDirectory() as d:
        store = PilotStore(d)
        summary = pilot_run.run_pilot(year=2026, month=8, client=client, telegram=telegram, store=store,
                                      screen=SCREEN, brand="Plural Health", competitors=["Helium Health"],
                                      voice="clear, practical", await_decision=True)
        slots = cal.cadence_slots(2026, 8)
        check("run: posts = slots minus screened", summary["posts"] == len(slots) - 1, str(summary["posts"]))
        check("run: one clinical slot screened", summary["flagged"] == 1)
        check("run: HTML + Excel written locally",
              (Path(d) / "calendar.html").exists() and (Path(d) / "calendar.xlsx").exists())
        check("run: research PDF written + sent as a plain document",
              (Path(d) / "research.pdf").exists()
              and any(u[0] == "sendDocument" and "reply_markup" not in u[1] for u in telegram.t.uploads))
        check("run: calendar HTML sent with approval buttons",
              any(u[0] == "sendDocument" and "reply_markup" in u[1] and u[2].endswith(".html") for u in telegram.t.uploads))
        check("run: decision recorded", summary["decision"] == "approve"
              and (Path(d) / "decisions.jsonl").exists())


def test_run_pilot_empty_calendar_graceful():
    # model returns junk for everything -> research fallback + empty calendar, NO crash
    telegram = TelegramClient("DRY", InMemoryTelegramTransport([]))
    with tempfile.TemporaryDirectory() as d:
        summary = pilot_run.run_pilot(year=2026, month=8, client=junk_client(),
                                      telegram=telegram, store=PilotStore(d), screen=SCREEN,
                                      brand="Plural Health", competitors=["Helium Health"],
                                      voice="v", await_decision=False)
        check("graceful: empty calendar returns cleanly (posts 0, no file, no crash)",
              summary["posts"] == 0 and summary["calendar_html"] is None)
        check("graceful: a 're-run' message was sent",
              any(m == "sendMessage" for m, _ in telegram.t.calls))


# ── agent sdk path ───────────────────────────────────────────────────────────
class _FB:
    def __init__(self, text): self.text = text
class _FM:
    def __init__(self, text): self.content = [_FB(text)]


def _sdk_fake(research, dirty, clean):
    calls = {"i": 0}
    async def q(*, prompt, options=None):
        calls["i"] += 1
        yield _FM(research if calls["i"] == 1 else dirty if calls["i"] == 2 else clean)
    return q


def test_agent_sdk_client():
    c = AgentSDKClient(query_fn=_sdk_fake('{"ok":true}', "", ""), options_cls=None)
    r = c.complete(role="draft", system="s",
                   messages=[{"role": "user", "content": [{"type": "text", "text": "hi"}]}])
    check("sdk: returns text from AssistantMessage/TextBlock", r.text == '{"ok":true}')


def test_await_offset_and_text():
    tt = InMemoryTelegramTransport([
        {"update_id": 5, "callback_query": {"id": "a", "data": "changes"}},
        {"update_id": 6, "message": {"text": "make captions shorter"}},
        {"update_id": 7, "callback_query": {"id": "b", "data": "approve"}},
    ])
    c = TelegramClient("X", tt)
    check("offset: first tap is 'changes'", c.await_decision(timeout_s=2, poll_s=1) == "changes")
    check("offset: then text reply captured", c.await_text_reply(timeout_s=2, poll_s=1) == "make captions shorter")
    check("offset: then 'approve' (nothing re-read)", c.await_decision(timeout_s=2, poll_s=1) == "approve")


def test_revise_loop():
    client = pilot_run.build_model_client(dry_run=True)
    tg = TelegramClient("DRY", InMemoryTelegramTransport([
        {"update_id": 1, "callback_query": {"id": "c1", "data": "changes"}},
        {"update_id": 2, "message": {"text": "shorter captions and more on claims interoperability"}},
        {"update_id": 3, "callback_query": {"id": "c2", "data": "approve"}},
    ]))
    with tempfile.TemporaryDirectory() as d:
        store = PilotStore(d)
        summary = pilot_run.run_pilot(year=2026, month=8, client=client, telegram=tg, store=store,
                                      screen=SCREEN, brand="Plural Health", competitors=["Helium Health"],
                                      voice="v", await_decision=True)
        check("revise: approved after one revision round",
              summary["decision"] == "approve" and summary["revision_rounds"] == 1, str(summary))
        cal_docs = [u for u in tg.t.uploads if u[0] == "sendDocument" and "reply_markup" in u[1]]
        check("revise: calendar re-sent after changes (2 approval PDFs)", len(cal_docs) == 2, str(len(cal_docs)))
        check("revise: asked the reviewer what to change",
              any(m == "sendMessage" and "What would you like to change" in p.get("text", "")
                  for m, p in tg.t.calls))
        rec = json.loads((Path(d) / "decisions.jsonl").read_text().splitlines()[-1])
        check("revise: decision record includes revision_rounds", rec.get("revision_rounds") == 1)


def test_revision_notes_reach_generator():
    seen = {}

    def transport(url, headers, body):
        payload = json.loads(body) if isinstance(body, (str, bytes)) else body
        seen["user"] = payload["messages"][-1]["content"][-1]["text"]
        return MockTransport.text(week_array())
    cal.generate_calendar(ModelClient(transport=transport), brand="Plural Health", year=2026,
                          month=8, voice="v", focus_themes=["x"], screen=SCREEN,
                          revision_notes="use fewer hashtags")
    check("revise: notes injected into the generation prompt",
          "REVISION REQUEST" in seen.get("user", "") and "fewer hashtags" in seen.get("user", ""))


def test_publish_github():
    import publish as pub
    calls = []

    def fake_request(method, url, headers=None, params=None, json=None):
        calls.append((method, json))
        return (404, {}) if method == "GET" else (201, {})
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False) as fh:
        fh.write("<html>cal</html>"); p = fh.name
    url = pub.publish_github(p, repo="plural/marketing-site", token="tok",
                             filename="2026-08.html", request=fake_request)
    check("publish: returns the hosted Pages URL",
          url == "https://plural.github.io/marketing-site/calendars/2026-08.html", str(url))
    check("publish: committed via PUT", any(m == "PUT" for m, _ in calls))

    def fake_update(method, url, headers=None, params=None, json=None):
        if method == "GET":
            return 200, {"sha": "abc123"}
        check("publish: update sends the existing sha", (json or {}).get("sha") == "abc123")
        return 200, {}
    pub.publish_github(p, repo="plural/marketing-site", token="tok",
                       filename="2026-08.html", request=fake_update)


def test_run_pilot_publish():
    client = pilot_run.build_model_client(dry_run=True)
    telegram = TelegramClient("DRY", InMemoryTelegramTransport(
        [{"update_id": 1, "callback_query": {"id": "c", "data": "approve"}}]))
    url = "https://plural.github.io/site/calendars/2026-08.html"
    with tempfile.TemporaryDirectory() as d:
        summary = pilot_run.run_pilot(
            year=2026, month=8, client=client, telegram=telegram, store=PilotStore(d), screen=SCREEN,
            brand="Plural Health", competitors=["Helium Health"], voice="v", await_decision=True,
            publish_calendar=lambda p, filename=None: url)
        link_msgs = [p for m, p in telegram.t.calls
                     if m == "sendMessage" and url in p.get("text", "")]
        check("publish: calendar link sent with approval buttons",
              link_msgs and "reply_markup" in link_msgs[0])
        check("publish: calendar delivered as a link, not a document",
              all("calendar" not in u[2] for u in telegram.t.uploads))
        check("publish: still approves + records", summary["decision"] == "approve")


def test_run_pilot_via_sdk():
    slots = cal.cadence_slots(2026, 8)
    client = AgentSDKClient(query_fn=_sdk_fake(RESEARCH_JSON, week_array(clinical=True), week_array()),
                            options_cls=None)
    telegram = TelegramClient("DRY", InMemoryTelegramTransport(
        [{"update_id": 1, "callback_query": {"id": "c", "data": "approve"}}]))
    with tempfile.TemporaryDirectory() as d:
        summary = pilot_run.run_pilot(year=2026, month=8, client=client, telegram=telegram,
                                      store=PilotStore(d), screen=SCREEN, brand="Plural Health",
                                      competitors=["Helium Health"], voice="v", await_decision=True)
        check("sdk run: end-to-end on the SDK client",
              summary["posts"] == len(slots) - 1 and summary["decision"] == "approve"
              and (Path(d) / "calendar.html").exists(), str(summary["posts"]))


# ── check auth ───────────────────────────────────────────────────────────────
def test_check_auth():
    import check_auth
    api = check_auth.inspect_auth({"ANTHROPIC_API_KEY": "sk-ant-x"})
    sub = check_auth.inspect_auth({})
    check("check_auth: flags API key vs subscription",
          api["api_key_set"] and "API KEY" in api["active_path"]
          and not sub["api_key_set"] and "API KEY" not in sub["active_path"])


def main() -> int:
    print("Local pilot — offline acceptance\n")
    print("brand:"); test_brand_config()
    print("prompts:"); test_prompt_loader()
    print("agent_io:"); test_parse_json(); test_complete_json_retry()
    print("research:"); test_research_telegram(); test_research_pdf()
    print("calendar:"); test_pillar_slots(); test_cadence_slots(); test_calendar_fields_and_screen(); test_calendar_resilience()
    test_render_xlsx(); test_render_html(); test_link_placement_map()
    print("visuals:"); test_post_visuals(); test_post_visuals_png_optional()
    print("telegram:"); test_telegram_flow(); test_group_chat_support()
    print("revise loop:"); test_await_offset_and_text(); test_revise_loop(); test_revision_notes_reach_generator()
    print("run:"); test_run_pilot_end_to_end(); test_run_pilot_empty_calendar_graceful()
    print("publish:"); test_publish_github(); test_run_pilot_publish()
    print("agent sdk:"); test_agent_sdk_client(); test_run_pilot_via_sdk()
    print("check auth:"); test_check_auth()
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
