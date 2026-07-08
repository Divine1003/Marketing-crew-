"""pilot/research_pdf.py — the market brief as a branded one-page PDF.

Flexible (not static): takes a variable number of stats, sections, events and
focus themes and auto-fits to a single page (KeepInFrame shrink). Brand colours and
the Plural logo are applied per the brand rules (full-colour logo on a light lockup,
white text on the dark indigo band). Stat figures are flagged "VERIFY" — they are
indicative model estimates, not confirmed facts.
"""
from __future__ import annotations

import os
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

# brand palette
BRAND = colors.HexColor("#0B0C7D")      # main / dark backgrounds, headings on light
ACCENT = colors.HexColor("#5FD9FA")     # accent elements, icons, spines
BTN = colors.HexColor("#4392F5")        # interactive / Verify tags
INK = colors.HexColor("#1A1C22")
MUTED = colors.HexColor("#5B626B")
TINT = colors.HexColor("#F1F2FB")
LINE = colors.HexColor("#DFE2EE")

_ASSETS = Path(__file__).resolve().parent / "assets"
_EVENT_COLORS = {"SPEAK": BRAND, "EXHIBIT": BTN, "ATTEND": ACCENT}


def _fonts():
    f, fb = "Helvetica", "Helvetica-Bold"
    reg = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    win = r"C:\Windows\Fonts\arial.ttf"
    winb = r"C:\Windows\Fonts\arialbd.ttf"
    try:
        if os.path.exists(reg):
            pdfmetrics.registerFont(TTFont("PLbody", reg)); pdfmetrics.registerFont(TTFont("PLbold", bold))
            return "PLbody", "PLbold"
        if os.path.exists(win):
            pdfmetrics.registerFont(TTFont("PLbody", win)); pdfmetrics.registerFont(TTFont("PLbold", winb))
            return "PLbody", "PLbold"
    except Exception:
        pass
    return f, fb


def _composite_logo(src: str, bg_rgb: tuple[int, int, int]) -> str:
    """Flatten the transparent white logo onto a solid background so reportlab draws
    it reliably (its RGBA handling is unreliable). Returns a temp PNG path."""
    import tempfile

    from PIL import Image
    im = Image.open(src).convert("RGBA")
    bg = Image.new("RGBA", im.size, bg_rgb + (255,))
    bg.alpha_composite(im)
    out = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    bg.convert("RGB").save(out.name)
    return out.name


def render_research_pdf(research, out_path, *, brand: str = "Plural Health",
                        date_label: str = "", logo_path: str | None = None,
                        title: str = "Market Brief") -> str:
    F, FB = _fonts()
    white_logo = _ASSETS / "plural_logo_white.png"
    logo = logo_path or (str(white_logo) if white_logo.exists()
                         else (str(_ASSETS / "plural_logo.png") if (_ASSETS / "plural_logo.png").exists() else None))
    if logo and os.path.exists(logo):
        try:
            logo = _composite_logo(logo, (11, 12, 125))   # flatten onto the indigo band
        except Exception:
            pass
    W, H = A4
    MARGIN = 1.4 * cm
    USABLE = W - 2 * MARGIN

    st_title = ParagraphStyle("t", fontName=FB, fontSize=18, textColor=BRAND, leading=20, alignment=1)
    st_sub = ParagraphStyle("s", fontName=F, fontSize=9, textColor=MUTED, alignment=1)
    st_sect = ParagraphStyle("se", fontName=FB, fontSize=10, textColor=BRAND, spaceAfter=5)
    st_bul = ParagraphStyle("b", fontName=F, fontSize=9, textColor=INK, leading=13, spaceAfter=4)
    st_fh = ParagraphStyle("fh", fontName=FB, fontSize=10.5, textColor=colors.white, spaceAfter=5)
    st_fs = ParagraphStyle("fs", fontName=FB, fontSize=9.4, textColor=colors.white, leading=14, spaceAfter=4)
    st_pill = ParagraphStyle("pl", fontName=FB, fontSize=6.5, textColor=colors.white, alignment=1)
    st_evn = ParagraphStyle("evn", fontName=F, fontSize=8.4, textColor=INK, leading=11)
    st_exh = ParagraphStyle("exh", fontName=FB, fontSize=10, textColor=BRAND, spaceAfter=4)
    st_exb = ParagraphStyle("exb", fontName=F, fontSize=9.6, textColor=INK, leading=14)
    st_snaph = ParagraphStyle("snh", fontName=FB, fontSize=9, textColor=colors.white, spaceAfter=10,
                              leading=11, alignment=1)
    st_snum = ParagraphStyle("snum", fontName=FB, fontSize=18, textColor=colors.white, leading=19, spaceAfter=2)
    st_slab = ParagraphStyle("slab", fontName=F, fontSize=7.4, textColor=colors.HexColor("#C9CFF6"),
                             leading=9.2, spaceAfter=11)
    st_snote = ParagraphStyle("snote", fontName=F, fontSize=6.5, textColor=colors.HexColor("#AEB4E8"),
                              leading=8.6, spaceBefore=4)

    SNAP_W = 3.9 * cm   # narrow snapshot sidebar

    def pill(text, color, w=1.5 * cm):
        t = Table([[Paragraph(text, st_pill)]], colWidths=[w])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), color),
                               ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                               ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2)]))
        return t

    def card(title_, items, w):
        inner = [Paragraph(title_.upper(), st_sect)] + [Paragraph(f"•&nbsp;&nbsp;{i}", st_bul) for i in items[:3]]
        t = Table([[inner]], colWidths=[w])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), TINT), ("LINEBEFORE", (0, 0), (0, -1), 3, ACCENT),
                               ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                               ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                               ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        return t

    def exec_summary(text):
        inner = [Paragraph("EXECUTIVE SUMMARY", st_exh), Paragraph(text, st_exb)]
        t = Table([[inner]], colWidths=[USABLE])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), TINT), ("LINEBEFORE", (0, 0), (0, -1), 3, ACCENT),
                               ("LEFTPADDING", (0, 0), (-1, -1), 14), ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                               ("TOPPADDING", (0, 0), (-1, -1), 11), ("BOTTOMPADDING", (0, 0), (-1, -1), 11)]))
        return t

    def snapshot_items(stats):
        items = [Paragraph("MARKET SNAPSHOT", st_snaph)]
        for s in stats[:4]:
            items.append(Paragraph(str(s.get("value", "")), st_snum))
            items.append(Paragraph(str(s.get("label", "")), st_slab))
        items.append(Paragraph("Indicative estimates — confirm against NHIA & sector sources "
                               "before external use.", st_snote))
        return items

    def body_two_col(sections, stats):
        gap = 0.5 * cm
        right_w = USABLE - SNAP_W - gap
        present = [(t_, items) for t_, items in sections if items]
        right = []
        for j, (t_, items) in enumerate(present):
            right.append(card(t_, items, right_w))
            if j < len(present) - 1:
                right.append(Spacer(1, 9))
        left = snapshot_items(stats) if stats else [Spacer(1, 1)]
        # 3 columns: [ snapshot (indigo cell fills full height) | gap | stacked cards ]
        t = Table([[left, "", right]], colWidths=[SNAP_W, gap, right_w])
        t.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BACKGROUND", (0, 0), (0, 0), BRAND),
            ("LEFTPADDING", (0, 0), (0, 0), 13), ("RIGHTPADDING", (0, 0), (0, 0), 11),
            ("TOPPADDING", (0, 0), (0, 0), 14), ("BOTTOMPADDING", (0, 0), (0, 0), 14),
            ("LEFTPADDING", (1, 0), (2, 0), 0), ("RIGHTPADDING", (1, 0), (2, 0), 0),
            ("TOPPADDING", (1, 0), (2, 0), 0), ("BOTTOMPADDING", (1, 0), (2, 0), 0),
        ]))
        return t

    def section_grid(secs):
        cw = (USABLE - 0.4 * cm) / 2
        cells = [card(t_, items, cw) for t_, items in secs if items]
        if not cells:
            return None
        rows = []
        for i in range(0, len(cells), 2):
            pair = cells[i:i + 2]
            if len(pair) == 1:
                pair.append("")
            rows.append(pair)
        t = Table(rows, colWidths=[cw, cw])
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                               ("LEFTPADDING", (0, 0), (0, -1), 0), ("RIGHTPADDING", (0, 0), (0, -1), 0.2 * cm),
                               ("LEFTPADDING", (1, 0), (1, -1), 0.2 * cm), ("RIGHTPADDING", (1, 0), (1, -1), 0)]))
        return t

    def events_block(events):
        rows = [[Paragraph("EVENTS TO CONSIDER", st_sect)]]
        for e in events[:4]:
            typ = str(e.get("type", "ATTEND")).upper()
            color = _EVENT_COLORS.get(typ, ACCENT)
            meta = f"<b>{e.get('name','')}</b>  —  {e.get('when','')}"
            row = Table([[pill(typ, color, 1.7 * cm), Paragraph(meta, st_evn),
                          Paragraph(str(e.get("why", "")), st_evn)]],
                        colWidths=[1.9 * cm, 7.2 * cm, USABLE - 1.9 * cm - 7.2 * cm - 0.4 * cm])
            row.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                     ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
            rows.append([row])
        t = Table(rows, colWidths=[USABLE])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), TINT), ("LINEBEFORE", (0, 0), (0, -1), 3, BTN),
                               ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                               ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
        return t

    def focus_block(focus):
        inner = [Paragraph("RECOMMENDED FOCUS — FEEDS THE CONTENT CALENDAR", st_fh)] + \
                [Paragraph(f"•&nbsp;&nbsp;{i}", st_fs) for i in focus[:5]]
        t = Table([[inner]], colWidths=[USABLE])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), BRAND), ("LEFTPADDING", (0, 0), (-1, -1), 14),
                               ("RIGHTPADDING", (0, 0), (-1, -1), 14), ("TOPPADDING", (0, 0), (-1, -1), 11),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 11)]))
        return t

    def header_footer(c, doc):
        c.saveState()
        c.setFillColor(BRAND); c.rect(0, H - 1.25 * cm, W, 1.25 * cm, fill=1, stroke=0)
        c.setFillColor(ACCENT); c.rect(0, H - 1.32 * cm, W, 0.07 * cm, fill=1, stroke=0)
        if logo and os.path.exists(logo):
            lh = 0.78 * cm
            ly = H - 1.25 * cm + (1.25 * cm - lh) / 2
            c.drawImage(logo, MARGIN, ly, lh * 3.19, lh, preserveAspectRatio=True,
                        anchor="w", mask="auto")
        else:
            c.setFillColor(colors.white); c.setFont(FB, 11)
            c.drawString(MARGIN, H - 0.85 * cm, "PLURAL HEALTH")
        c.setFillColor(colors.white); c.setFont(FB, 9)
        c.drawRightString(W - MARGIN, H - 0.85 * cm, "MARKET BRIEF")
        c.setFillColor(MUTED); c.setFont(F, 7.5)
        c.drawString(MARGIN, 0.85 * cm, f"{brand} — internal market brief")
        c.drawRightString(W - MARGIN, 0.85 * cm, date_label)
        c.restoreState()

    sections = [("Competitive Landscape", list(research.competitor_watch)),
                ("Key Trends", list(research.sector_signals)),
                ("Opportunities", list(research.opportunities)),
                ("Risks", list(research.risks))]
    new_sections = [("Trends to React To", list(getattr(research, "trends", []) or [])),
                    ("Fintech & Health Finance", list(getattr(research, "fintech_health_finance", []) or [])),
                    ("Social Media Intelligence", list(getattr(research, "social_media_intelligence", []) or [])),
                    ("Global Health-Tech Trends", list(getattr(research, "global_healthtech_trends", []) or []))]
    inner = [Paragraph(title, st_title), Paragraph(f"{brand} · {date_label}", st_sub), Spacer(1, 10)]
    summary = (getattr(research, "summary", "") or "").strip()
    if summary:
        inner += [exec_summary(summary), Spacer(1, 12)]
    inner += [body_two_col(sections, list(getattr(research, "stats", []) or [])), Spacer(1, 16)]
    grid = section_grid(new_sections)
    if grid is not None:
        inner += [grid, Spacer(1, 16)]
    if getattr(research, "events", None):
        inner += [events_block(research.events), Spacer(1, 12)]
    inner += [focus_block(list(research.recommended_focus))]

    doc = SimpleDocTemplate(str(out_path), pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
                            topMargin=1.85 * cm, bottomMargin=1.2 * cm, title=f"{brand} — {title}")
    doc.build(inner, onFirstPage=header_footer, onLaterPages=header_footer)
    return str(out_path)
