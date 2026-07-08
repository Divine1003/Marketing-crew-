"""pilot/content_calendar.py — monthly content calendar (HTML + Excel).

Slots are planned from the guide's content pillars and posting frequencies; one model
call per week fills each slot (date · platform · pillar) with topic / format / hook /
full caption / hashtags. Link placement is derived per platform (locked rule). Every
slot is run through the scanner no-go screen (topic + hook + caption); clinical drafts
are dropped and counted.

Two renders:
  • HTML — the approval copy, published to a link (or sent as a file), with a per-platform
           post-count summary; each post shows date, platform, pillar, format, hook,
           caption, link placement, hashtags.
  • XLSX — the editable working copy saved locally (adds topic + a status column).
"""
from __future__ import annotations

import base64
import random
from calendar import monthrange
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

from agent_io import complete_json
import prompt_loader
import brand as brandcfg

# Content pillars (confirmed mix) — value-first: thought leadership, insight and engagement
# dominate; only "Product Spotlight" actively promotes a product. Platforms per pillar keep
# product a minority on every channel. per_week/per_month are used only by the legacy
# pillar_slots(); the active cadence_slots() uses the platform lists to rotate pillars.
CONTENT_PILLARS = [
    {"name": "Hospital POV",                   "goal": "for hospital owners, CMOs, medical directors",
     "per_week": 1, "platforms": ["linkedin"]},
    {"name": "Pharmacy Business",              "goal": "for pharmacy owners and pharmacists",
     "per_week": 1, "platforms": ["linkedin", "x"]},
    {"name": "Digital Transformation in Africa", "goal": "industry insight and trends",
     "per_week": 1, "platforms": ["linkedin", "x", "facebook"]},
    {"name": "AI in Healthcare",               "goal": "global and African context",
     "per_week": 1, "platforms": ["linkedin", "x", "instagram"]},
    {"name": "Policy and Revenue",             "goal": "NHIA, insurance, healthcare business growth",
     "per_month": 2, "platforms": ["linkedin", "facebook"]},
    {"name": "Product Spotlight",              "goal": "NeoEHR, NeoInsure, NeoPharmacy beta, myNeo Health only — never Neo PrimaryCare",
     "per_week": 1, "platforms": ["linkedin", "x", "instagram", "facebook"]},
    {"name": "Patient Stories",                "goal": "illustrative sample scenarios only, clearly labelled, never presented as real",
     "per_week": 1, "platforms": ["instagram", "facebook"]},
    {"name": "Engagement",                     "goal": "polls, open questions, opinion posts, AMAs",
     "per_week": 2, "platforms": ["x", "linkedin", "instagram", "facebook"]},
]
POSITIONING = brandcfg.POSITIONING or (
    "Plural Health builds Africa's health infrastructure — fast, integrated, and built "
    "to help hospitals, pharmacies, and governments deliver connected care.")

DEFAULT_CADENCE = {"linkedin": 3, "x": 4, "instagram": 2, "facebook": 2}  # legacy: posts PER WEEK
# per platform (used only by month_slots). The ACTIVE planner uses PLATFORM_CADENCE below.

# Active cadence — growth-oriented weekly volumes, applied flexibly. per_week is either a
# fixed number or a (low, high) range picked per week; max_per_day caps a platform's posts
# per day. Themes still come from CONTENT_PILLARS (each slot is tagged with a pillar).
PLATFORM_CADENCE = {
    "linkedin":  {"per_week": 5, "max_per_day": 1},   # 5/week, at most one a day
    "x":         {"per_week": (7, 10)},                # flexible 7-10/week
    "instagram": {"per_week": 3},                      # 3 feed posts/week
    "facebook":  {"per_week": 3},                      # 3/week
}
# Instagram Stories (~3-5/day) are always-on engagement handled by the reactive lanes,
# not part of the calendared feed posts above.
STORIES_PER_DAY = (3, 5)
# locked link rule (matches pipeline/specs.yaml), shown human-readable
LINK_PLACEMENT = {"linkedin": "First comment", "x": "First comment",
                  "instagram": "Bio", "facebook": "Body"}
XLSX_COLUMNS = ["Date", "Platform", "Pillar", "Topic", "Format", "Hook",
                "Caption", "Link Placement", "Hashtags", "Status"]
DEFAULT_STATUS = "Draft"

# Prompts live in prompts/calendar.system.md and prompts/calendar.user.md (edit there).


@dataclass
class Entry:
    date: str
    platform: str
    pillar: str
    topic: str
    hook: str
    format: str
    caption: str
    link_placement: str
    hashtags: str
    status: str = DEFAULT_STATUS


def business_days(year: int, month: int) -> list[date]:
    n = monthrange(year, month)[1]
    return [d for day in range(1, n + 1) if (d := date(year, month, day)).weekday() < 5]


def _spread(items: list, k: int) -> list:
    if k >= len(items):
        return items
    step = len(items) / k
    return [items[int(i * step)] for i in range(k)]


def month_slots(year: int, month: int, cadence: dict[str, int] | None = None) -> list[tuple[str, str]]:
    cadence = cadence or DEFAULT_CADENCE
    weeks: dict[int, list[date]] = {}
    for d in business_days(year, month):
        weeks.setdefault(d.isocalendar()[1], []).append(d)
    slots: list[tuple[str, str]] = []
    for _, days in sorted(weeks.items()):
        for platform, per_week in cadence.items():
            for d in _spread(days, per_week):
                slots.append((d.isoformat(), platform))
    slots.sort(key=lambda s: (s[0], s[1]))
    return slots


def pillar_slots(year: int, month: int, pillars: list[dict] | None = None) -> list[tuple[str, str, str]]:
    """Plan (date, platform, pillar) slots from the guide's per-pillar frequencies:
    per_week x (weeks in month) or a fixed per_month, spread across business days, with
    each pillar's posts rotated across its preferred platforms."""
    pillars = pillars or CONTENT_PILLARS
    bdays = business_days(year, month)
    num_weeks = len({d.isocalendar()[1] for d in bdays}) or 1
    slots: list[tuple[str, str, str]] = []
    for pil in pillars:
        count = pil.get("per_month") or pil.get("per_week", 0) * num_weeks
        plats = pil.get("platforms") or ["linkedin"]
        for k, d in enumerate(_spread(bdays, int(count))):
            slots.append((d.isoformat(), plats[k % len(plats)], pil["name"]))
    slots.sort(key=lambda s: (s[0], s[1], s[2]))
    return slots


def _platform_pillars(pillars: list[dict] | None = None) -> dict[str, list[str]]:
    """Map each platform to the pillars that use it (from the guide), for theme rotation."""
    out: dict[str, list[str]] = {}
    for pil in pillars or CONTENT_PILLARS:
        for p in pil.get("platforms", []):
            out.setdefault(p, []).append(pil["name"])
    return out


def _place(days: list, n: int, max_per_day: int | None) -> list:
    """Place n posts across the week's days, round-robin, honouring max_per_day (None=unlimited)."""
    if n <= 0 or not days:
        return []
    counts = {d: 0 for d in days}
    out: list = []
    i = 0
    while len(out) < n:
        if max_per_day is not None and all(counts[d] >= max_per_day for d in days):
            break                                   # every day is full — can't place more
        d = days[i % len(days)]
        if max_per_day is None or counts[d] < max_per_day:
            counts[d] += 1
            out.append(d)
        i += 1
    return sorted(out)


def cadence_slots(year: int, month: int, cadence: dict | None = None,
                  pillars: list[dict] | None = None) -> list[tuple[str, str, str]]:
    """Plan (date, platform, pillar) slots from per-platform weekly volumes (PLATFORM_CADENCE).
    per_week may be a fixed int or a (low, high) range picked per week (flexible); max_per_day
    caps a platform per day (e.g. LinkedIn once/day). Partial weeks scale by their business-day
    fraction. Each slot is tagged with a pillar that uses that platform. Deterministic per month."""
    cadence = cadence or PLATFORM_CADENCE
    ppill = _platform_pillars(pillars)
    weeks: dict[int, list[date]] = {}
    for d in business_days(year, month):
        weeks.setdefault(d.isocalendar()[1], []).append(d)
    rng = random.Random(year * 100 + month)
    slots: list[tuple[str, str, str]] = []
    rot: dict[str, int] = {}
    for _, days in sorted(weeks.items()):
        frac = len(days) / 5.0                       # 5 business days = a full week
        for platform, cfg in cadence.items():
            pw = cfg.get("per_week", 0)
            target = rng.randint(pw[0], pw[1]) if isinstance(pw, (tuple, list)) else pw
            n = round(target * frac)
            plist = ppill.get(platform) or [platform.title()]
            for d in _place(days, n, cfg.get("max_per_day")):
                r = rot.get(platform, 0)
                slots.append((d.isoformat(), platform, plist[r % len(plist)]))
                rot[platform] = r + 1
    slots.sort(key=lambda s: (s[0], s[1], s[2]))
    return slots


def _fmt_hashtags(v) -> str:
    if isinstance(v, list):
        v = " ".join(str(x) for x in v)
    v = (v or "").strip()
    if not v:
        return ""
    tags = [t if t.startswith("#") else f"#{t}" for t in v.replace(",", " ").split()]
    return " ".join(tags[:2])


def _build_entry(d: str, p: str, pillar: str, f: dict) -> Entry:
    return Entry(date=d, platform=p, pillar=pillar, topic=f.get("topic", ""),
                 hook=f.get("hook", ""), format=f.get("format", "single_image"),
                 caption=f.get("caption", ""), link_placement=LINK_PLACEMENT.get(p, "Body"),
                 hashtags=_fmt_hashtags(f.get("hashtags", "")), status=DEFAULT_STATUS)


def _generate_chunk(client, brand: str, voice: str, focus: list[str],
                    month_label: str, chunk_slots: list[tuple[str, str, str]],
                    revision_notes: str | None = None) -> list:
    slot_lines = "\n".join(f"{i+1}. {d} · {p} · {pil}" for i, (d, p, pil) in enumerate(chunk_slots))
    user = prompt_loader.render("calendar.user.md", month=month_label,
                                focus=", ".join(focus) or "n/a", n=len(chunk_slots), slots=slot_lines)
    if revision_notes:
        user += ("\n\nREVISION REQUEST from the reviewer — apply to EVERY post in this batch: "
                 f"{revision_notes}")
    out = complete_json(client, role="draft",
                        system=prompt_loader.render("calendar.system.md", brand=brand,
                                                    products=brandcfg.products_line(),
                                                    personas=brandcfg.personas_line(),
                                                    voice=voice, positioning=POSITIONING),
                        user=user, max_tokens=6000)
    return out if isinstance(out, list) else []


def generate_calendar(client, *, brand: str, year: int, month: int, voice: str,
                      focus_themes: list[str], cadence: dict | None = None,
                      screen=None, revision_notes: str | None = None,
                      pillars: list[dict] | None = None) -> tuple[list[Entry], list[dict]]:
    """Generate the month WEEK BY WEEK from the platform cadence (PLATFORM_CADENCE), so each
    model call stays small and reliable. Volumes come from the cadence (LinkedIn/X/IG/FB per
    week, applied flexibly); each slot's theme comes from a content pillar. A week that fails
    to parse (even after the retry in complete_json) is skipped with a warning — the run always
    completes with whatever succeeded. When revision_notes is set, changes apply to every post."""
    slots = cadence_slots(year, month, cadence, pillars)
    month_label = f"{year}-{month:02d}"
    weeks: dict[int, list[tuple[str, str, str]]] = {}
    for d, p, pil in slots:
        weeks.setdefault(date.fromisoformat(d).isocalendar()[1], []).append((d, p, pil))

    entries: list[Entry] = []
    flagged: list[dict] = []
    for wk in sorted(weeks):
        wslots = weeks[wk]
        try:
            filled = _generate_chunk(client, brand, voice, focus_themes, month_label,
                                     wslots, revision_notes=revision_notes)
        except Exception as exc:   # noqa: BLE001 - keep the run alive on any chunk failure
            print(f"[calendar] week {wk}: generation failed, skipped ({exc.__class__.__name__})")
            continue
        for (d, p, pil), f in zip(wslots, filled):
            if not isinstance(f, dict):
                continue
            e = _build_entry(d, p, pil, f)
            if screen and screen.check(f"{e.topic} {e.hook} {e.caption}"):
                flagged.append({**asdict(e), "reason": "no-go screen"})
                continue
            entries.append(e)
    return entries, flagged


# ── Excel working copy ───────────────────────────────────────────────────────
def render_xlsx(entries: list[Entry], path: str | Path, *, brand: str = "Plural Health",
                month_label: str = "") -> str:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = "Calendar"
    ws.append(XLSX_COLUMNS)
    for c in range(1, len(XLSX_COLUMNS) + 1):
        cell = ws.cell(row=1, column=c)
        cell.font = Font(name="Arial", bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="2F6BC4")
        cell.alignment = Alignment(vertical="center")

    for e in sorted(entries, key=lambda x: (x.date, x.platform)):
        ws.append([e.date, e.platform, e.pillar, e.topic, e.format, e.hook,
                   e.caption, e.link_placement, e.hashtags, e.status])

    widths = {"Date": 12, "Platform": 11, "Pillar": 20, "Topic": 38, "Format": 14,
              "Hook": 38, "Caption": 60, "Link Placement": 15, "Hashtags": 22, "Status": 12}
    for i, col in enumerate(XLSX_COLUMNS, start=1):
        ws.column_dimensions[get_column_letter(i)].width = widths.get(col, 18)
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, max_col=len(XLSX_COLUMNS)):
        for cell in row:
            cell.font = Font(name="Arial")
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(XLSX_COLUMNS))}{ws.max_row}"
    path = str(path)
    wb.save(path)
    return path


# ── HTML calendar (approval view) ────────────────────────────────────────────
PLATFORM_LABEL = {"linkedin": "LinkedIn", "x": "X", "instagram": "Instagram", "facebook": "Facebook"}
PLATFORM_COLOR = {"linkedin": "#0A66C2", "x": "#0F1419", "instagram": "#C13584", "facebook": "#1877F2"}
_ASSETS = Path(__file__).resolve().parent / "assets"


def platform_counts(entries: list[Entry]) -> dict[str, int]:
    c = Counter(e.platform for e in entries)
    return {p: c.get(p, 0) for p in PLATFORM_LABEL}


def _logo_data_uri(logo_path: str | None) -> str:
    p = Path(logo_path) if logo_path else (_ASSETS / "plural_logo.png")
    try:
        return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode()
    except Exception:
        return ""


def _white_logo_uri() -> str:
    """White logo for dark backgrounds (brand rule); falls back to the full-colour one."""
    for name in ("plural_logo_white.png", "plural_logo.png"):
        p = _ASSETS / name
        if p.exists():
            return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode()
    return ""


def _esc(s: str) -> str:
    import html as _h
    return _h.escape(s or "")


def render_html(entries: list[Entry], path: str | Path, *, brand: str = "Plural Health",
                month_label: str = "", logo_path: str | None = None) -> str:
    counts = platform_counts(entries)
    total = sum(counts.values())
    logo = _white_logo_uri()   # dark band -> white logo

    tiles = "".join(
        f'<div class="tile" style="--pc:{PLATFORM_COLOR[p]}">'
        f'<span class="tile-n">{counts[p]}</span>'
        f'<span class="tile-l">{PLATFORM_LABEL[p]}</span></div>'
        for p in PLATFORM_LABEL)
    tiles += (f'<div class="tile tile-total"><span class="tile-n">{total}</span>'
              f'<span class="tile-l">Total posts</span></div>')

    by_week: dict[int, list[Entry]] = {}
    for e in sorted(entries, key=lambda x: (x.date, x.platform)):
        by_week.setdefault(date.fromisoformat(e.date).isocalendar()[1], []).append(e)

    weeks_html = []
    for wk, items in by_week.items():
        cards = []
        for e in items:
            col = PLATFORM_COLOR.get(e.platform, "#0B0C7D")
            tags = "".join(f'<span class="tag">{_esc(t)}</span>' for t in e.hashtags.split()) if e.hashtags else ""
            cards.append(f"""
        <article class="post" style="--pc:{col}">
          <div class="post-h">
            <span class="date">{_esc(e.date)}</span>
            <span class="badge" style="background:{col}">{_esc(PLATFORM_LABEL.get(e.platform, e.platform))}</span>
            <span class="pillar">{_esc(e.pillar)}</span>
          </div>
          <div class="meta">{_esc(e.format)} &middot; link: {_esc(e.link_placement)} &middot; {_esc(e.status)}</div>
          <p class="hook">{_esc(e.hook)}</p>
          <p class="caption">{_esc(e.caption)}</p>
          <div class="tags">{tags}</div>
        </article>""")
        weeks_html.append(
            f'<section class="week"><h2>Week {wk} <span class="wk-n">{len(items)} posts</span></h2>'
            f'<div class="grid">{"".join(cards)}</div></section>')

    logo_html = f'<img class="logo" src="{logo}" alt="Plural Health">' if logo else '<b>PLURAL HEALTH</b>'
    doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(brand)} — Content Calendar · {_esc(month_label)}</title>
<style>
  :root {{ --brand:#0B0C7D; --accent:#5FD9FA; --btn:#4392F5; --ink:#1A1C22;
    --muted:#5B626B; --line:#E4E7F2; --tint:#F3F5FC; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:#EDEFF6; color:var(--ink);
    font-family:"Segoe UI",system-ui,-apple-system,Arial,sans-serif; line-height:1.5; }}
  .band {{ background:var(--brand); color:#fff; padding:16px 28px; display:flex;
    align-items:center; gap:16px; border-bottom:4px solid var(--accent); }}
  .band .logo {{ height:32px; display:block; }}
  .band .title {{ font-weight:700; font-size:18px; }}
  .band .month {{ margin-left:auto; font-size:13px; opacity:.85; letter-spacing:.03em; text-transform:uppercase; }}
  main {{ max-width:1080px; margin:0 auto; padding:22px 20px 60px; }}
  .summary {{ display:flex; flex-wrap:wrap; gap:12px; margin:6px 0 22px; }}
  .tile {{ flex:1; min-width:120px; background:#fff; border:1px solid var(--line);
    border-radius:12px; padding:14px 16px; border-left:5px solid var(--pc, var(--brand)); }}
  .tile-total {{ --pc:var(--brand); background:var(--brand); color:#fff; border-color:var(--brand); }}
  .tile-n {{ display:block; font-size:26px; font-weight:800; line-height:1; }}
  .tile-l {{ display:block; font-size:12px; color:var(--muted); margin-top:4px; }}
  .tile-total .tile-l {{ color:#c9d0ff; }}
  .week {{ margin-bottom:22px; }}
  .week h2 {{ font-size:14px; text-transform:uppercase; letter-spacing:.05em; color:var(--brand);
    border-bottom:1px solid var(--line); padding-bottom:6px; margin:0 0 12px;
    display:flex; align-items:center; gap:10px; }}
  .wk-n {{ font-size:11px; font-weight:600; color:var(--muted); background:var(--tint);
    padding:2px 8px; border-radius:20px; letter-spacing:0; text-transform:none; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(320px,1fr)); gap:12px; }}
  .post {{ background:#fff; border:1px solid var(--line); border-left:4px solid var(--pc);
    border-radius:10px; padding:12px 14px; }}
  .post-h {{ display:flex; align-items:center; gap:8px; flex-wrap:wrap; margin-bottom:5px; }}
  .date {{ font-size:12px; color:var(--muted); font-variant-numeric:tabular-nums; }}
  .badge {{ color:#fff; font-size:10px; font-weight:700; padding:2px 8px; border-radius:20px;
    text-transform:uppercase; letter-spacing:.03em; }}
  .pillar {{ font-size:12px; font-weight:600; color:var(--brand); }}
  .meta {{ font-size:11px; color:var(--muted); margin-bottom:7px; }}
  .hook {{ font-weight:600; margin:0 0 6px; font-size:13.5px; }}
  .caption {{ margin:0 0 8px; font-size:12.5px; color:#33373f; }}
  .tags {{ display:flex; flex-wrap:wrap; gap:5px; }}
  .tag {{ font-size:10.5px; color:var(--btn); background:#eef4ff; padding:1px 7px; border-radius:20px; }}
  footer {{ max-width:1080px; margin:0 auto; padding:0 20px 40px; color:var(--muted); font-size:11px; }}
  @media print {{ body {{ background:#fff; }} .post,.tile {{ break-inside:avoid; }} }}
</style></head>
<body>
  <div class="band">{logo_html}<span class="title">Content Calendar</span>
    <span class="month">{_esc(month_label)}</span></div>
  <main>
    <div class="summary">{tiles}</div>
    {"".join(weeks_html)}
  </main>
  <footer>{_esc(brand)} — draft content calendar for approval. Marketing themes only; no clinical/health advice.</footer>
</body></html>"""
    path = str(path)
    Path(path).write_text(doc, encoding="utf-8")
    return path
