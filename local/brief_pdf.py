"""local/brief_pdf.py — render this run's Researcher Brief to a well-structured PDF document.

The Brief is the Researcher's real deliverable (crew/researcher.Brief): the narrative sections (sector
movement, competitor watch, lessons, tactics, what people ask) and disagreements that are NAMED but
never settled. The "Things Plural should do this week" section is the actual set of suggestions this
run's Researcher produced (passed in from the ledger — the Brief dataclass itself does not carry them).

LOCAL-RUN NOTE: `events` is Scout's event digest, merged in here ONLY so the local test PDF is one
document. In the real build Scout's events ride in the Friday pack, SEPARATE from this brief. This merge
is a local testing convenience and is labelled as such in the PDF; it is not the real architecture.
"""
from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

# ── brand palette (look.md indigo + a small functional set) ──
INDIGO = colors.HexColor("#0B0C7D")
INK = colors.HexColor("#1b1b24")
SECONDARY = colors.HexColor("#5a5a6b")
MUTED = colors.HexColor("#9a9aa8")
LINE = colors.HexColor("#e4e4ec")
ACCENT = INDIGO
SUCCESS = colors.HexColor("#1a7f4b")
DANGER = colors.HexColor("#b3261e")
WARN_BG = colors.HexColor("#fff1dc")
WARN_TX = colors.HexColor("#8a5a00")
PILL_BG = colors.HexColor("#eeeef4")
CARD_BG = colors.HexColor("#f7f7fb")
HEADER_TX = colors.HexColor("#eaeaf6")

_ss = getSampleStyleSheet()
S_LEAD = ParagraphStyle("lead", parent=_ss["Normal"], fontSize=10.5, leading=16, textColor=INK)
S_LABEL = ParagraphStyle("label", parent=_ss["Normal"], fontSize=8, leading=11, textColor=SECONDARY,
                         spaceBefore=2, spaceAfter=2, fontName="Helvetica-Bold")
S_BULLET = ParagraphStyle("bullet", parent=_ss["Normal"], fontSize=9.6, leading=14, textColor=INK)
S_DOT = ParagraphStyle("dot", parent=_ss["Normal"], fontSize=11, leading=14)
S_CARD_H = ParagraphStyle("cardh", parent=_ss["Normal"], fontSize=11, leading=15, textColor=INK,
                          fontName="Helvetica-Bold")
S_CARD_WHY = ParagraphStyle("cardwhy", parent=_ss["Normal"], fontSize=9.4, leading=13.5, textColor=SECONDARY)
S_PILL = ParagraphStyle("pill", parent=_ss["Normal"], fontSize=7.4, leading=9, textColor=SECONDARY,
                        alignment=TA_LEFT)
S_PILL_W = ParagraphStyle("pillw", parent=S_PILL, textColor=WARN_TX)
S_EV = ParagraphStyle("ev", parent=_ss["Normal"], fontSize=8.8, leading=12, textColor=INK)
S_EV_H = ParagraphStyle("evh", parent=S_EV, textColor=colors.white, fontName="Helvetica-Bold")
S_NOTE = ParagraphStyle("note", parent=_ss["Normal"], fontSize=8, leading=12, textColor=MUTED)
S_DIS = ParagraphStyle("dis", parent=_ss["Normal"], fontSize=9.4, leading=14, textColor=INK)

PILLAR_LABEL = {"category_education": "category education", "point_of_view": "point of view",
                "proof": "proof", "product": "product", "company": "company"}
FULL = 170 * mm      # content width inside A4 margins


def _clean(s: str) -> str:
    s = (s or "").strip()
    return s if not s or s.endswith((".", "!", "?")) else s + "."


def _header(week_start: str):
    inner = Table([[Paragraph("<b>Plural</b>", ParagraphStyle("m", parent=S_LEAD, textColor=HEADER_TX, fontSize=12)),
                    Paragraph(f"week of {week_start}", ParagraphStyle("wk", parent=S_NOTE, textColor=HEADER_TX,
                                                                      alignment=2, fontSize=8))]],
                  colWidths=[FULL * 0.6, FULL * 0.4 - 24])
    inner.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                               ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    title = Paragraph("Weekly research brief",
                      ParagraphStyle("t", parent=S_LEAD, textColor=colors.white, fontSize=17,
                                     fontName="Helvetica-Bold", spaceBefore=8))
    sub = Paragraph("Internal only. Not for publication.",
                    ParagraphStyle("s", parent=S_NOTE, textColor=HEADER_TX))
    box = Table([[inner], [title], [sub]], colWidths=[FULL])
    box.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), INDIGO),
                             ("LEFTPADDING", (0, 0), (-1, -1), 16), ("RIGHTPADDING", (0, 0), (-1, -1), 16),
                             ("TOPPADDING", (0, 0), (0, 0), 14), ("BOTTOMPADDING", (0, -1), (-1, -1), 14),
                             ("TOPPADDING", (0, 1), (-1, -1), 0)]))
    return box


def _lead_box(text: str):
    t = Table([[Paragraph(text, S_LEAD)]], colWidths=[FULL])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), CARD_BG),
                           ("LEFTPADDING", (0, 0), (-1, -1), 14), ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                           ("TOPPADDING", (0, 0), (-1, -1), 11), ("BOTTOMPADDING", (0, 0), (-1, -1), 11),
                           ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE), ("LINEABOVE", (0, 0), (-1, -1), 0.4, LINE),
                           ("LINEBEFORE", (0, 0), (-1, -1), 0.4, LINE), ("LINEAFTER", (0, 0), (-1, -1), 0.4, LINE)]))
    return t


def _esc(s: str) -> str:
    """Escape model text for reportlab's mini-markup (so a stray & or < does not break the render)."""
    return escape(s or "")


def _short_url(u: str) -> str:
    u = (u or "").replace("https://", "").replace("http://", "").rstrip("/")
    return u if len(u) <= 52 else u[:49] + "…"


def _src_link(url: str) -> str:
    """A small clickable source link, or an honest 'no source' flag when a citation is missing."""
    if not url:
        return '<font color="#b3261e" size="8">[no source]</font>'
    return f'<link href="{_esc(url)}"><font color="#0b0c7d" size="8">[{_esc(_short_url(url))}]</font></link>'


def _finding_markup(f, italic: bool) -> str:
    """A Finding -> one bullet's markup: the text, then a small dated, clickable source link beneath it.
    This is where researcher.md's 'every claim carries a source link' becomes visible in the document."""
    text = getattr(f, "text", None) or (f if isinstance(f, str) else "")
    src = getattr(f, "source", "") or ""
    date = getattr(f, "date", "") or ""
    body = f"<i>{_esc(text)}</i>" if italic else _esc(text)
    meta = []
    if date:
        meta.append(_esc(date))
    if src:
        meta.append(f'<link href="{_esc(src)}"><font color="#0b0c7d">{_esc(_short_url(src))}</font></link>')
    else:
        meta.append('<font color="#b3261e">no source</font>')   # honest: an uncited claim is flagged
    return body + f'<br/><font size="7" color="#9a9aa8">{" · ".join(meta)}</font>'


def _bullets(items, dot_color=ACCENT, colors_map=None, italic=False):
    """A list of bullet rows: a small coloured dot + the Finding's text + its source link."""
    rows = []
    for f in items or []:
        text = getattr(f, "text", None) or (f if isinstance(f, str) else "")
        c = colors_map(text) if colors_map else dot_color
        dot = Paragraph(f'<font color="#{c.hexval()[2:]}">&#9679;</font>', S_DOT)
        rows.append([dot, Paragraph(_finding_markup(f, italic), S_BULLET)])
    if not rows:
        rows = [[Paragraph("", S_DOT), Paragraph("Nothing notable this week.", S_BULLET)]]
    t = Table(rows, colWidths=[10, FULL - 10])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("LEFTPADDING", (0, 0), (0, -1), 0), ("RIGHTPADDING", (0, 0), (0, -1), 4),
                           ("LEFTPADDING", (1, 0), (1, -1), 0),
                           ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return t


def _pills(tags, flags):
    cells, styles, x = [], [], 0
    for t in tags:
        cells.append(_pill_cell(t, PILL_BG, S_PILL, styles, x)); x += 1
    for f in flags:
        cells.append(_pill_cell(f, WARN_BG, S_PILL_W, styles, x)); x += 1
    if not cells:
        return Spacer(1, 0)
    tbl = Table([cells], colWidths=None, hAlign="LEFT")
    tbl.setStyle(TableStyle(styles + [("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                      ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
    return tbl


def _pill_cell(text, bg, style, styles, col):
    styles += [("BACKGROUND", (col, 0), (col, 0), bg),
               ("LEFTPADDING", (col, 0), (col, 0), 7), ("RIGHTPADDING", (col, 0), (col, 0), 7),
               ("TOPPADDING", (col, 0), (col, 0), 3), ("BOTTOMPADDING", (col, 0), (col, 0), 3)]
    return Paragraph(text, style)


def _suggestion_card(n, s):
    head = Paragraph(f"{n}. {s['headline']}", S_CARD_H)
    why = Paragraph(_clean(s.get("why", "")), S_CARD_WHY)
    pills = _pills(s.get("tags", []), s.get("flags", []))
    inner = Table([[head], [why], [pills]], colWidths=[FULL - 28])
    inner.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                               ("TOPPADDING", (0, 0), (0, 0), 0), ("BOTTOMPADDING", (0, 0), (0, 0), 5),
                               ("TOPPADDING", (0, 1), (0, 1), 0), ("BOTTOMPADDING", (0, 1), (0, 1), 8),
                               ("TOPPADDING", (0, 2), (0, 2), 0), ("BOTTOMPADDING", (0, 2), (0, 2), 0)]))
    card = Table([[inner]], colWidths=[FULL])
    card.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), CARD_BG),
                              ("LINEBEFORE", (0, 0), (-1, -1), 2.4, INDIGO),
                              ("BOX", (0, 0), (-1, -1), 0.4, LINE),
                              ("LEFTPADDING", (0, 0), (-1, -1), 14), ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                              ("TOPPADDING", (0, 0), (-1, -1), 11), ("BOTTOMPADDING", (0, 0), (-1, -1), 11)]))
    return card


def _events_table(events):
    header = [Paragraph("Do", S_EV_H), Paragraph("Event", S_EV_H), Paragraph("When", S_EV_H),
              Paragraph("Why it is worth it", S_EV_H)]
    rows = [header]
    for e in events or []:
        rows.append([Paragraph(f"<b>{e['action']}</b>", S_EV),
                     Paragraph(f"{e['name']}<br/><font size=7 color='#9a9aa8'>{e.get('location','')}</font>", S_EV),
                     Paragraph(e.get("date", ""), S_EV),
                     Paragraph(_clean(e.get("why", "")), S_EV)])
    t = Table(rows, colWidths=[FULL * 0.12, FULL * 0.32, FULL * 0.16, FULL * 0.40])
    st = [("BACKGROUND", (0, 0), (-1, 0), INDIGO), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
          ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
          ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE), ("BOX", (0, 0), (-1, -1), 0.4, LINE)]
    for i in range(1, len(rows)):
        if i % 2 == 0:
            st.append(("BACKGROUND", (0, i), (-1, i), CARD_BG))
    t.setStyle(TableStyle(st))
    return t


def _section(flow, n, title, body):
    flow.append(Spacer(1, 12))
    flow.append(Paragraph(f"{n} &middot; {title.upper()}", S_LABEL))
    flow.append(Spacer(1, 3))
    flow.append(body)


def _build_lead(brief, suggestions) -> str:
    bits = []
    if brief.sector_movement:
        bits.append(_esc(_clean(brief.sector_movement[0].text)))
    if brief.competitor_watch:
        bits.append(_esc(_clean(brief.competitor_watch[0].text)))
    n = len(suggestions)
    bits.append(f"{n} suggestion{'s' if n != 1 else ''} below, strongest first — everything above exists to justify them.")
    return " ".join(bits)


def render_brief_pdf(brief, suggestions, events, out_path: str | Path) -> str:
    """Render a researcher.Brief (+ real suggestions + Scout's event digest) to a structured PDF."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(out), pagesize=A4, topMargin=16 * mm, bottomMargin=16 * mm,
                            leftMargin=20 * mm, rightMargin=20 * mm, title="Weekly research brief")
    flow = [_header(brief.week_start), Spacer(1, 14), _lead_box(_build_lead(brief, suggestions))]

    n = 1
    _section(flow, n, "Sector movement", _bullets(brief.sector_movement)); n += 1
    _section(flow, n, "Competitor watch", _bullets(brief.competitor_watch, dot_color=DANGER)); n += 1
    _section(flow, n, "Lessons from other markets",
             _bullets(brief.lessons_other_markets,
                      colors_map=lambda t: DANGER if t.lower().startswith("failed") else SUCCESS)); n += 1
    if getattr(brief, "tactics_worth_stealing", None):
        _section(flow, n, "Tactics worth stealing", _bullets(brief.tactics_worth_stealing)); n += 1
    _section(flow, n, "What people are asking", _bullets(brief.what_people_ask, italic=True)); n += 1

    # ── the deliverable, set apart ──
    flow.append(Spacer(1, 16))
    flow.append(Paragraph(f"{n} &middot; THINGS PLURAL SHOULD DO THIS WEEK", S_LABEL))
    flow.append(Paragraph("the demo weekly calendar (Editor's output on seeded demo canon) — "
                          "not from the live research above", S_NOTE))
    flow.append(Spacer(1, 8))
    for i, s in enumerate(suggestions, 1):
        flow.append(KeepTogether(_suggestion_card(i, s)))
        flow.append(Spacer(1, 8))
    n += 1

    if brief.disagreements:
        rows = []
        for d in brief.disagreements:
            rows.append(Paragraph(f"<b>{_esc(d.topic)}</b> &nbsp;<font color='#9a9aa8' size=8>named, not settled</font>", S_DIS))
            rows.append(Paragraph(f"&#9679; {_esc(d.position_a)} {_src_link(d.source_a)}", S_DIS))
            rows.append(Paragraph(f"&#9679; {_esc(d.position_b)} {_src_link(d.source_b)}", S_DIS))
        _section(flow, n, "What could not be resolved", KeepTogether(rows)); n += 1

    # ── LOCAL-RUN ONLY: Scout's event digest, merged in for testing ──
    if events:
        flow.append(Spacer(1, 16))
        flow.append(Paragraph(f"{n} &middot; EVENT OPPORTUNITIES", S_LABEL))
        flow.append(Paragraph("sourced from <b>Scout's</b> event digest — not Researcher — and merged here for the "
                              "local test only", S_NOTE))
        flow.append(Spacer(1, 6))
        flow.append(_events_table(events))

    flow.append(Spacer(1, 16))
    flow.append(Table([[Paragraph(
        "Local-run note: in the real build, event opportunities ride in <b>Scout's Friday pack</b>, "
        "SEPARATE from this Researcher brief. They are merged into this one PDF only so the local test "
        "has a single document to look at. This is not the real architecture.", S_NOTE)]],
        colWidths=[FULL], style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), WARN_BG), ("LEFTPADDING", (0, 0), (-1, -1), 12),
            ("RIGHTPADDING", (0, 0), (-1, -1), 12), ("TOPPADDING", (0, 0), (-1, -1), 9),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 9)])))

    doc.build(flow)
    return str(out)
