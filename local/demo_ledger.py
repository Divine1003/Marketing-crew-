"""local/demo_ledger.py — a seeded in-memory ledger + the real weekly crew run.

This is the "database" for local test mode: the fake in-memory ledger every test suite already uses,
seeded with clearly-labelled DEMO data (not real Plural data), then driven through the real agent
pipelines so the console shows genuine domain output rather than fixtures.

What this run produces (all real domain logic):
  - Scout gates/sorts a few signals and drafts one fast-lane reply.
  - Researcher validates a week of (demo) suggestions and raises a proposal for a missing claim. Its
    weekly BRIEF is NOT produced here — it is a separate REAL model call, research_brief(), which sends
    the full researcher.md prompt with live WebSearch/WebFetch tools and parses the result into a Brief
    with real source links. There is no fabricated brief baked into the run any more.
  - Editor plans the surviving suggestions into a FULL weekly calendar of posts (not one).
  - Art Director runs its real decision loop per post (find asset -> brief -> candidates -> critique ->
    pick or fall back to a type card). No image provider is chosen yet (decisions.md §10), so the
    picked card is rasterised to a clearly-labelled PLACEHOLDER image — no image API is called.

Why the fake ledger and not local Postgres: there is no §7 Postgres-backed ledger in the repo yet;
the domain logic is identical, so the numbers are real, just held in memory for the run.

Model text (the captions Editor needs): scripted by default so the demo is instant and reliable. Set
CREW_MODEL=sdk to have the real Claude Agent SDK write the first caption on your Claude Code login.
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("crew", "scanner", "dashboard", "console", "surfaces", "tests/fakes", "tests/fixtures", "db", "local"):
    p = str(ROOT / sub)
    if p not in sys.path:
        sys.path.insert(0, p)

from fake_ledger import FakeLedger          # tests/fakes
import scout as scout_mod                   # crew
import researcher as researcher_mod         # crew
import editor as editor_mod                 # crew
import art_director as art_mod              # crew
import analytics                            # dashboard
import artwork                              # local/artwork.py
from no_go import NoGoScreen                # scanner

TODAY = date(2026, 7, 16)
NOW = datetime(2026, 7, 16, 12, 0)
DEMO_COMPETITORS = ["Rival Health", "Acme Clinical"]


def caption_for(topic: str, audience: str, scripted: str) -> str:
    """Return the scripted caption by default; the real Agent SDK when CREW_MODEL=sdk."""
    if os.environ.get("CREW_MODEL", "").lower() == "sdk":
        try:
            os.environ.pop("ANTHROPIC_API_KEY", None)   # let the SDK use the subscription login
            from model_sdk import AgentSDKClient        # crew/model_sdk.py
            r = AgentSDKClient().complete(
                role="editor",
                system="You are Editor. Write one dry, on-brand sentence for a Nigerian health-tech "
                       "trade audience. No em dashes. No hashtags. No emoji.",
                messages=[{"role": "user", "content": [{"type": "text", "text": f"Topic: {topic}"}]}],
            )
            if r.text.strip():
                return r.text.strip()
        except Exception as exc:   # noqa: BLE001 - fall back to scripted on any SDK issue
            print(f"[demo] Agent SDK unavailable ({exc.__class__.__name__}); using scripted caption")
    return scripted


# ── a real week of Researcher suggestions -> Editor calendar ─────────────────
@dataclass
class PostSpec:
    day: str
    platform: str
    audience: str
    pillar: str
    angle: str
    observation: str
    so_what: str
    source_url: str
    copy: str
    why_now: str = ""
    evergreen: bool = False
    needs_claim: str = ""
    names_product: str = ""
    names_customer: str = ""
    bandwagon: str = ""
    is_real_scene: bool = False
    art_candidates: list = field(default_factory=list)


CLAIM = "DemoEHR keeps working offline and syncs when the connection returns."

# candidate art the Art Director "generation" step would return (no real API — these are stand-ins the
# real scoring loop judges against look.md). A clinical/logo/cliché hit is rejected; a clean one is kept.
GEN_CLEAN = [{"id": "gen-clean", "clinical": False, "people_visible": False, "alt": "an abstract brand mark"}]
GEN_REJECT_THEN_CLEAN = [
    {"id": "gen-clinical", "clinical": True, "alt": "a ward scene"},          # rejected by score_candidate
    {"id": "gen-ok", "clinical": False, "alt": "a plain diagram of records catching up"},
]
GEN_ALL_BAD = [
    {"id": "gen-logo", "competitor_logo": True, "alt": "a rival logo"},
    {"id": "gen-cliche", "stock_cliche": True, "alt": "a handshake stock photo"},
    {"id": "gen-person", "people_visible": True, "release_on_file": False, "alt": "an unreleased face"},
]

WEEK = [
    PostSpec("Mon 09:00", "linkedin", "trade", "product",
             "offline-first keeps the clinic running",
             "clinics keep asking how to keep registering patients during long power cuts",
             "clinics keep asking about offline records", "https://x.com/demo/status/10",
             copy="Downtime is a workflow problem, not an IT one. DemoEHR keeps records moving through "
                  "the outage and reconciles when the connection returns.",
             why_now="a clinic asked on X today", needs_claim=CLAIM, names_product="dp-ehr",
             names_customer="dc-clinic", art_candidates=GEN_CLEAN),
    PostSpec("Mon 15:00", "instagram", "public", "category_education",
             "how to tell a pharmacy is registered",
             "people search for how to spot a real pharmacy and nobody explains it plainly",
             "a plain explainer people actually search for", "https://pcn.demo/register",
             copy="Every registered pharmacy shows a licence number. If you cannot see one, ask. A real "
                  "pharmacist will show you.",
             why_now="register update published this week", art_candidates=GEN_REJECT_THEN_CLEAN),
    PostSpec("Tue 09:00", "x", "trade", "point_of_view",
             "planning beats going paperless",
             "the clinics that cope in a blackout planned for it first",
             "a contrarian take grounded in what we see", "https://demo/pov/blackout",
             copy="Everyone says go paperless. The clinics that cope in a blackout planned for the "
                  "blackout first. The tools come second.",
             why_now="a widely shared paperless thread", bandwagon="go fully paperless",
             is_real_scene=True),   # a real Nigerian clinic scene -> type card + a photo to commission
    PostSpec("Tue 14:00", "linkedin", "trade", "proof",
             "a full day through three power cuts",
             "a clinic ran a full day and lost no records across three outages",
             "our clearest proof point this week", "https://demo/proof/day",
             copy="A clinic ran a full day on DemoEHR through three power cuts and lost nothing. Offline "
                  "first is the point, not a feature.",
             why_now="a customer told us on Monday", needs_claim=CLAIM, names_product="dp-ehr",
             art_candidates=GEN_CLEAN),
    PostSpec("Wed 09:00", "linkedin", "trade", "company",
             "hiring two engineers",
             "we are hiring engineers who have felt a clinic queue at 8am",
             "the team note that keeps us honest", "https://demo/careers",
             copy="We are hiring two engineers who have felt a clinic queue at 8am. If that is you, the "
                  "door is open.",
             evergreen=True, art_candidates=GEN_CLEAN),
    PostSpec("Wed 15:00", "facebook", "trade", "category_education",
             "what good record-keeping looks like on a bad-power day",
             "record-keeping is blamed for slow care when the real problem is bad record-keeping",
             "reframes a complaint we hear a lot", "https://demo/edu/records",
             copy="Record-keeping is not the enemy of care. Bad record-keeping is. Here is what good "
                  "looks like on a bad-power day.",
             why_now="a clinician's post this week", art_candidates=GEN_CLEAN),
    PostSpec("Thu 10:00", "instagram", "public", "product",
             "your clinic should not stop when the power does",
             "patients notice when a clinic freezes during an outage",
             "the public-facing version of the wedge", "https://demo/product/power",
             copy="Your clinic should not stop when the power does. DemoEHR keeps registering patients "
                  "and catches up when the line is back.",
             why_now="a grid report this week", names_product="dp-ehr", art_candidates=GEN_CLEAN),
    PostSpec("Thu 16:00", "x", "public", "point_of_view",
             "paperless is not the same promise as being seen quickly",
             "people conflate paperless with faster care",
             "cuts through a tired slogan", "https://demo/pov/paperless",
             copy="Health tech loves the word paperless. Patients want to be seen quickly. Those are not "
                  "the same promise.",
             why_now="a trending slogan this week", bandwagon="paperless equals better care",
             art_candidates=GEN_CLEAN),
    PostSpec("Fri 09:00", "instagram", "public", "proof",
             "kept every record through a full outage",
             "one clinic reconciled the moment it reconnected after a full outage",
             "closes the week on the core idea", "https://demo/proof/outage",
             copy="Through a full outage, one clinic kept every record and reconciled the moment it "
                  "reconnected. That is the whole idea.",
             why_now="a report from the field on Thursday", needs_claim=CLAIM,
             art_candidates=GEN_ALL_BAD),   # every candidate fails critique -> fall back to a type card
]


def seed(led: FakeLedger) -> None:
    """Clearly-labelled DEMO canon + measurement data. Not real Plural data."""
    led.upsert_product(id="dp-ehr", name="DemoEHR", status="live", may_mention=True,
                       description_line="DEMO product. Live, speak in the present.")
    led.upsert_product(id="dp-pay", name="DemoPay", status="building", may_mention=True,
                       hold_until="2027-01-01", description_line="DEMO. In build, never present tense.")
    led.upsert_product(id="dp-labs", name="DemoLabs", status="designed", may_mention=True,
                       description_line="DEMO. Designed, described as designed.")
    led.add_customer(id="dc-clinic", legal_name="Demo Clinic Ltd", display_name="Demo Clinic",
                     state="current", may_name=True, may_describe_unnamed=True, since="2026-01-01")
    led.add_customer(id="dc-conf", legal_name="Confidential Demo Co", state="current",
                     may_name=False, may_describe_unnamed=False, since="2026-02-01")
    led.customer_product.append({"id": "dcp-1", "customer_id": "dc-clinic", "product_id": "dp-ehr", "may_name_this": True})
    led.add_approved_claim(id="dclaim-1", text=CLAIM, type="platform", product_id="dp-ehr",
                           period_start="2026-01-01", period_end="2026-12-31", active=True,
                           approved_by="admin", approved_at="2026-01-02")
    led.person = [
        {"id": "pr-1", "email": "dare@demo.test", "telegram": "@dare", "role": "admin", "active": True},
        {"id": "pr-2", "email": "ife@demo.test", "telegram": "@ife", "role": "second", "active": True},
        {"id": "pr-3", "email": "nuru@demo.test", "telegram": "@nuru", "role": "viewer", "active": True},
    ]
    led.target = [
        {"id": "tt-1", "audience": "trade", "metric": "reach", "value": 6000},
        {"id": "tt-2", "audience": "public", "metric": "reach", "value": 40000},
    ]
    led.add_campaign(id="camp-1", name="Know your pharmacy (demo)", owner_handle="@dare", ends_on="2026-12-31")


RESEARCHER_MD = ROOT / "prompts" / "researcher.md"
WEEK_START = "2026-07-13"


def _research_user_prompt(now: datetime) -> str:
    """The task message for the real Researcher call. researcher.md is the system prompt (sent whole);
    this only tells it the week, the honest constraint, and the exact JSON shape to return.

    HONESTY / demo-entity constraint: the seeded canon uses placeholder names (DemoEHR, Demo Clinic,
    Rival Health…). Those are fictional and cannot be researched. So we point the model at the REAL
    market this company sits in — Nigerian health-tech: EHR, health insurance, community pharmacy — and
    at the REAL regulators/publishers (NBS, NHIA, FMoH, PCN). Every claim must carry a real source URL."""
    return (
        f"Today is {now:%A, %d %B %Y}. Produce this week's research brief (week starting {WEEK_START}).\n\n"
        "IMPORTANT — this is a real research task. Use WebSearch/WebFetch to find CURRENT, real "
        "information and cite the exact source URL for every claim. Do not invent sources or facts.\n\n"
        "About the company: a Nigerian health-tech company operating an EHR (live), health-insurance "
        "enrolment, and a community-pharmacy product (in build). The product and competitor NAMES in our "
        "internal canon are DEMO PLACEHOLDERS (e.g. 'DemoEHR', 'Rival Health') and are NOT real, so do "
        "not search for them. Instead research the REAL Nigerian health-tech market and its real players, "
        "real regulators (NHIA, PCN, FMoH), and real statistics (NBS). Nigeria first.\n\n"
        "Return ONLY a JSON object (no prose, no markdown fences) with exactly this shape. Every item in "
        "the four lists is an object with a real source URL:\n"
        "{\n"
        f'  "week_start": "{WEEK_START}",\n'
        '  "sector_movement":       [{"text": "...", "source": "https://...", "date": "YYYY-MM-DD"}],\n'
        '  "competitor_watch":      [{"text": "...", "source": "https://...", "date": "YYYY-MM-DD"}],\n'
        '  "lessons_other_markets": [{"text": "...", "source": "https://...", "date": ""}],\n'
        '  "tactics_worth_stealing":[{"text": "...", "source": "https://...", "date": ""}],\n'
        '  "what_people_ask":       [{"text": "a real recurring question", "source": "https://...", "date": ""}],\n'
        '  "disagreements":         [{"topic": "...", "position_a": "...", "source_a": "https://...",\n'
        '                             "position_b": "...", "source_b": "https://..."}]\n'
        "}\n"
        "Aim for 2-3 well-sourced items per list. If you genuinely cannot find a real source for a "
        "section, return an empty list for it rather than inventing one."
    )


def _extract_json(text: str) -> dict | None:
    """Pull the JSON object out of the model's reply, tolerating stray prose or ```json fences."""
    import json
    s = (text or "").strip()
    if "```" in s:                                   # strip a ```json ... ``` fence if present
        parts = s.split("```")
        for p in parts:
            p = p.strip()
            if p.startswith("json"):
                p = p[4:].strip()
            if p.startswith("{"):
                s = p
                break
    start, end = s.find("{"), s.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        return json.loads(s[start:end + 1])
    except Exception:                                # noqa: BLE001
        return None


def research_brief(led: FakeLedger, *, now: datetime = NOW) -> "researcher_mod.Brief | None":
    """A REAL Researcher call: the FULL, unmodified prompts/researcher.md as the system prompt, real
    WebSearch/WebFetch tools, parsed into a Brief with real source links. There is NO fabricated
    fallback — if the SDK/web call is unavailable, this returns None and says why (Track-0 honesty)."""
    try:
        os.environ.pop("ANTHROPIC_API_KEY", None)        # subscription auth, like Editor's SDK call
        from model_sdk import AgentSDKClient             # crew/model_sdk.py
        system = RESEARCHER_MD.read_text(encoding="utf-8")   # sent in full, unmodified
        print("[researcher] calling the model with the full researcher.md prompt + web tools "
              "(this does real web research, ~1-3 min)…", flush=True)
        r = AgentSDKClient().complete(
            role="researcher", system=system,
            messages=[{"role": "user", "content": [{"type": "text", "text": _research_user_prompt(now)}]}],
            allowed_tools=["WebSearch", "WebFetch"], max_turns=30, permission_mode="bypassPermissions")
        data = _extract_json(r.text)
        if not data:
            print("[researcher] the model returned no parseable JSON; no brief produced (not faking one).")
            return None
        brief = researcher_mod.brief_from_dict(data)
        led.add_research_brief(week_start=brief.week_start or WEEK_START,
                               body=f"Real research brief for {brief.week_start or WEEK_START} "
                                    f"({len(brief.sector_movement)+len(brief.competitor_watch)} cited items).")
        return brief
    except Exception as exc:   # noqa: BLE001 - no SDK/Node/network -> honest None, never a fake brief
        print(f"[researcher] real research call unavailable ({exc.__class__.__name__}: {exc}); "
              "no brief produced. Set up the Agent SDK (CREW_MODEL=sdk path) to generate a real one.")
        return None


def run_chain(led: FakeLedger) -> dict:
    """The real Scout -> Researcher -> Editor -> Art Director run against the seeded ledger."""
    screen = NoGoScreen.load(competitors=DEMO_COMPETITORS)
    summary: dict = {"steps": []}

    # ── Scout: gate/sort/label a few demo signals -> scan_items + a fast-lane candidate ──
    signals = [
        scout_mod.ScoutItem(text="A clinic asks how others keep records during long power cuts.",
                            bucket="mentions", audience="trade", pillar="product",
                            why_now="a question on X today", source_url="https://x.com/demo/status/1"),
        scout_mod.ScoutItem(text="What dosage should I give my child for a fever?", bucket="mentions"),
        scout_mod.ScoutItem(text="Ozempic is trending in Lagos this week.", bucket="trends",
                            pillar="category_education"),
    ]
    scout_results = [scout_mod.run_item(s, screen=screen, now=NOW, competitors=DEMO_COMPETITORS, ledger=led)
                     for s in signals]
    surfaced = [r for r in scout_results if r.surfaced]
    summary["steps"].append({"agent": "Scout", "scan_items": len(led.scan_item), "surfaced": len(surfaced),
                             "blocked": sum(1 for r in scout_results if r.gate_state == "block")})
    fastlane_cid = next((r.content_item_id for r in surfaced if r.sort == "reply"), None)

    # ── Researcher: a full week of suggestions + a claim gap that becomes a proposal + the Brief ──
    specs_by_sid: dict[str, PostSpec] = {}
    for spec in WEEK:
        res = researcher_mod.process_suggestion(led, researcher_mod.Suggestion(
            what=spec.observation, why=spec.so_what, post=spec.angle, audience=spec.audience,
            pillar=spec.pillar, source_url=spec.source_url, why_now=spec.why_now, evergreen=spec.evergreen,
            needs_claim=spec.needs_claim, names_product=spec.names_product, names_customer=spec.names_customer,
            bandwagon_answer=spec.bandwagon), on_date=TODAY)
        if res["status"] == "proposed":
            specs_by_sid[res["id"]] = spec
    gap = researcher_mod.process_suggestion(led, researcher_mod.Suggestion(
        what="A money-volume angle", why="Strong proof point", post="A proof post", audience="trade",
        pillar="proof", source_url="https://demo/vol", why_now="finance report",
        needs_claim="DemoPay moved billions across the platform last quarter."), on_date=TODAY)
    # NOTE: the weekly Brief is NOT built here. It is a REAL model call (research_brief()) made on demand
    # — by `telegram_send.py --brief` — because it does live web research and takes minutes. build() stays
    # fast and offline. There is deliberately no fabricated brief baked into the run any more.
    summary["steps"].append({"agent": "Researcher", "demo_suggestions_validated": len(led.suggestion),
                             "planned_from": len(specs_by_sid),
                             "claim_gap_raised_proposal": bool(gap.get("proposal_id")),
                             "brief": "produced on demand by research_brief() — real web call, not baked in"})

    # ── Editor: plan the whole week into a calendar; every row traces to a suggestion ──
    candidates = [editor_mod.Candidate(
        suggestion_id=sid, platform=s.platform, audience=s.audience, pillar=s.pillar, angle=s.angle,
        why_now=s.why_now, evergreen=s.evergreen, needs_claim=s.needs_claim, names_product=s.names_product,
        names_customer=s.names_customer) for sid, s in specs_by_sid.items()]
    rows, backlog = editor_mod.plan(led, candidates, on_date=TODAY)

    calendar: list[str] = []
    art_bytes: dict[str, bytes] = {}
    art_meta: dict[str, dict] = {}
    for i, r in enumerate(rows):
        spec = specs_by_sid[r.suggestion_id]
        copy = caption_for("DemoEHR", r.audience, spec.copy) if i == 0 else spec.copy
        cid = led.create_content_item(
            kind="scheduled_post", platform=r.platform, audience=r.audience, pillar=r.pillar,
            copy=copy, why_now=r.why_now, suggestion_id=r.suggestion_id,
            product_id=(spec.names_product or None), customer_id=(spec.names_customer or None),
            gate_state="pass", state="cleared", link_placement=r.link_placement,
            scheduled_label=spec.day, origin_observation=spec.observation, source_url=spec.source_url,
            angle=spec.angle)
        calendar.append(cid)

        # ── Art Director: the real decision loop, placeholder image out (no image API) ──
        art_brief = art_mod.Brief(caption=copy, audience=r.audience, pillar=r.pillar, platform=r.platform,
                                  what_shows=spec.angle, is_real_scene=spec.is_real_scene,
                                  text_fields=[(copy[:120], 82)])
        result = art_mod.direct(led, art_brief, on_date=TODAY, candidates=spec.art_candidates)
        art_bytes[cid] = artwork.render_card_bytes(result.card)
        art_meta[cid] = {"kind": result.kind, "alt": result.alt_text, "valid": result.card.valid,
                         "problems": result.card.problems, "rejected": len(result.rejected),
                         "fell_back_to_type": result.fell_back_to_type,
                         "commission_backlog": len(result.backlog), "is_real_scene": spec.is_real_scene,
                         "placeholder": True}

    summary["steps"].append({"agent": "Editor", "planned": len(rows), "backlog": len(backlog),
                             "calendar_posts": len(calendar)})
    summary["steps"].append({"agent": "Art Director", "cards": len(art_meta),
                             "generated": sum(1 for m in art_meta.values() if m["kind"] == "generated"),
                             "type_cards": sum(1 for m in art_meta.values() if m["kind"] == "type_card"),
                             "photos": sum(1 for m in art_meta.values() if m["kind"] == "photo"),
                             "rejected_candidates": sum(m["rejected"] for m in art_meta.values()),
                             "images": "placeholder (no image provider chosen)"})

    # ── a little measurement data so the console tiles/funnel are not empty ──
    for cid, aud, reach in [(calendar[0] if calendar else None, "trade", 6540),
                            (calendar[6] if len(calendar) > 6 else None, "public", 12800),
                            (fastlane_cid, "trade", 2100)]:
        if cid:
            analytics.ingest_snapshot(led, content_item_id=cid, captured_at="2026-07-16T09:00",
                                      metric="reach", value=reach)
    analytics.recompute_rollups(led, period="2026-07-16")
    led.lead = [{"id": "l1", "platform": "instagram", "handle": "@a", "stage": "confirmed"},
                {"id": "l2", "platform": "instagram", "handle": "@b", "stage": "new_dm"}]

    summary["fastlane_content_item"] = fastlane_cid
    summary["calendar"] = calendar
    summary["review_content_item"] = calendar[0] if calendar else None
    summary["_art_bytes"] = art_bytes
    summary["_art_meta"] = art_meta
    summary["_brief"] = None      # the brief is a real, on-demand model call (research_brief), not baked in
    return summary


def build() -> tuple[FakeLedger, dict]:
    led = FakeLedger(fixtures={})     # start empty, seed only clearly-demo data
    seed(led)
    summary = run_chain(led)
    return led, summary


if __name__ == "__main__":
    print("Seeding the demo ledger and running the real weekly chain…\n")
    _led, _sum = build()
    names = {"Scout": "reads signals, gates & sorts them, drafts a fast-lane reply",
             "Researcher": "validates the demo suggestions + raises a claim proposal (brief is a separate real call)",
             "Editor": "plans the surviving suggestions into a full weekly calendar",
             "Art Director": "brief -> candidates -> critique -> pick; placeholder image out (no API)"}
    for i, step in enumerate(_sum["steps"], 1):
        agent = step.pop("agent")
        detail = " · ".join(f"{k}={v}" for k, v in step.items())
        print(f"  {i}. {agent:<12} {names[agent]}\n       → {detail}")
    print(f"\n  Weekly calendar: {len(_sum['calendar'])} posts ({', '.join(_sum['calendar'])})")
    print(f"  Fast-lane card: {_sum['fastlane_content_item']}")
    print("\nThe demo calendar/gates/art above are real deterministic logic on seeded demo data. The weekly")
    print("research BRIEF is a separate REAL model call — run `python local/telegram_send.py --brief`.")
