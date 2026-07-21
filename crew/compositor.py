"""crew/compositor.py — the compositor (Stream H). Code renders text, never a model.

Art Director produces the artwork and hands the WORDS back as fields; this module composites them.
A model drawing text misspells Nigerian names, mangles naira figures and invents licence numbers, so
here the text is carried verbatim and measured, not drawn. Contrast is computed (WCAG), not eyeballed;
nothing is smaller than 28px on a 1080px canvas; an image with no alt text is unfinished.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

MIN_FONT_1080 = 28          # px, on a 1080px canvas (look.md)
CONTRAST_MIN = 4.5          # WCAG AA for large text


# ── measured contrast (WCAG relative luminance) ──────────────────────────────
def _linear(c: int) -> float:
    c = c / 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def _luminance(rgb: tuple[int, int, int]) -> float:
    r, g, b = (_linear(x) for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg: tuple[int, int, int], bg: tuple[int, int, int]) -> float:
    """Measured contrast ratio between two colours (1.0 .. 21.0)."""
    l1, l2 = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def min_font_for(height: int) -> int:
    return round(MIN_FONT_1080 * (height / 1080))


@dataclass
class TextField:
    text: str                                   # carried VERBATIM — never redrawn by a model
    font_px: int
    color: tuple[int, int, int] = (255, 255, 255)
    x: int = 64
    y: int = 64


@dataclass
class RenderedCard:
    w: int
    h: int
    background: tuple[int, int, int]
    fields: list[TextField]
    alt_text: str = ""
    background_asset: str | None = None         # a cleared photo id, or None for a solid type card
    valid: bool = True
    problems: list[str] = field(default_factory=list)


def composite(*, w: int, h: int, background: tuple[int, int, int], fields: list[TextField],
              alt_text: str, background_asset: str | None = None) -> RenderedCard:
    """Compose text fields onto a canvas. Text is preserved exactly. Contrast and size are checked;
    missing alt text makes the card invalid. Returns a RenderedCard with problems listed."""
    problems: list[str] = []
    mf = min_font_for(h)
    for f in fields:
        if background_asset is None:            # contrast is measurable against a solid field
            cr = contrast_ratio(f.color, background)
            if cr < CONTRAST_MIN:
                problems.append(f"contrast {cr:.2f}:1 below {CONTRAST_MIN}:1 for {f.text[:24]!r}")
        if f.font_px < mf:
            problems.append(f"font {f.font_px}px below the {mf}px minimum for {f.text[:24]!r}")
    if not alt_text:
        problems.append("no alt text — the image is unfinished")
    return RenderedCard(w, h, background, list(fields), alt_text, background_asset,
                        valid=not problems, problems=problems)


def render_png(card: RenderedCard, out_path: str | Path) -> str:
    """Rasterise a card to a real PNG via Pillow. The composited text is exactly card.fields[*].text."""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (card.w, card.h), card.background)
    draw = ImageDraw.Draw(img)
    for f in card.fields:
        font = None
        for p in ("arial.ttf", r"C:\Windows\Fonts\arial.ttf",
                  "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
            try:
                font = ImageFont.truetype(p, f.font_px); break
            except Exception:
                continue
        draw.text((f.x, f.y), f.text, fill=f.color, font=font or ImageFont.load_default())
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "PNG")
    return str(out)
