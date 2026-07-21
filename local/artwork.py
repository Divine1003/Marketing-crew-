"""local/artwork.py — rasterise an Art Director card to a PLACEHOLDER PNG, in memory.

No image provider has been chosen yet (canon/decisions.md §10), so we do NOT call any image API. The
Art Director's real decision loop still runs (crew/art_director.direct); this just turns the card it
picks into a plain placeholder: the brand indigo block with the caption text and a clear
"placeholder" footer burned in. Bytes are returned in memory — nothing is written to disk, so the
in-memory-only constraint holds.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "crew"))
import compositor  # noqa: E402  (crew/compositor.py — RenderedCard)

PLACEHOLDER_FOOTER = "placeholder — no image provider chosen yet"


def _wrap(draw, text: str, font, max_w: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if draw.textlength(trial, font=font) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def render_card_bytes(card: compositor.RenderedCard) -> bytes:
    """A RenderedCard -> PNG bytes. Solid brand background + the card's verbatim text + a footer tag.
    This is the placeholder stand-in for real generated art; it calls no external service."""
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (card.w, card.h), card.background)
    draw = ImageDraw.Draw(img)

    def _font(px: int):
        for p in ("arial.ttf", r"C:\Windows\Fonts\arial.ttf",
                  "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
            try:
                return ImageFont.truetype(p, px)
            except Exception:
                continue
        return ImageFont.load_default()

    # the caption text the Art Director carried on the card, wrapped
    text = card.fields[0].text if card.fields else card.alt_text
    body = _font(max(28, card.h // 18))
    margin = card.w // 12
    lines = _wrap(draw, text, body, card.w - 2 * margin)
    line_h = (body.size if hasattr(body, "size") else card.h // 18) + 12
    y = (card.h - line_h * len(lines)) // 2 - card.h // 12
    for ln in lines:
        draw.text((margin, y), ln, fill=card.fields[0].color if card.fields else (255, 255, 255), font=body)
        y += line_h

    # the placeholder footer, clearly marking this as not real art
    foot = _font(max(22, card.h // 34))
    fw = draw.textlength(PLACEHOLDER_FOOTER, font=foot)
    draw.rectangle([(0, card.h - card.h // 9), (card.w, card.h)], fill=(0, 0, 0))
    draw.text(((card.w - fw) // 2, card.h - card.h // 9 + card.h // 44),
              PLACEHOLDER_FOOTER, fill=(255, 255, 255), font=foot)

    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()
