"""crew/art_director.py — Art Director (Stream H). Follows prompts/art-director.md and look.md.

Decides what the picture is, finds or makes it, looks at it, and remakes it. Source order is fixed:
a cleared Drive photograph first, then type, then generation (diagrams/abstractions/objects only).
An asset with unknown rights or a person without a release does not exist to it (the Stream-B
may_use_asset gate). A real Nigerian clinical/retail scene with no cleared photo is NOT generated —
it becomes a type card plus a backlog entry to commission the photograph. Three rounds, then type.

Art Director never draws text (the compositor does), never posts, and never writes canon (it proposes).
Everything goes to Guardian's card pass.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import gates
import compositor
from compositor import TextField

BRAND_INDIGO = (11, 12, 125)     # look.md #0B0C7D
INK = (255, 255, 255)
MAX_ROUNDS = 3


@dataclass
class Brief:
    caption: str
    audience: str = "trade"
    pillar: str = "category_education"
    platform: str = "linkedin"
    canvas: tuple[int, int] = (1080, 1080)
    what_shows: str = ""
    what_not: str = ""
    why: str = ""
    is_real_scene: bool = False               # a real Nigerian clinical/retail setting
    prefer_assets: list[str] = field(default_factory=list)   # cleared Drive asset ids to consider
    text_fields: list[tuple[str, int]] = field(default_factory=list)  # (text, font_px) to composite


@dataclass
class ArtResult:
    kind: str                                 # photo | generated | type_card
    card: compositor.RenderedCard
    alt_text: str
    brief: Brief
    rejected: list = field(default_factory=list)
    backlog: list = field(default_factory=list)
    fell_back_to_type: bool = False


def find_cleared_asset(ledger, brief: Brief, on_date: date):
    """Cleared folders only. An unknown-rights or person-without-release asset does not exist here."""
    for aid in brief.prefer_assets:
        if gates.may_use_asset(ledger, aid, on_date).allowed:
            return ledger.get_asset(aid)
    return None


def score_candidate(candidate: dict) -> tuple[bool, list[str]]:
    """Look at a generated candidate against look.md. Any hit rejects it."""
    problems = []
    if candidate.get("people_visible") and not candidate.get("release_on_file"):
        problems.append("a person we cannot prove we may use")
    if candidate.get("clinical"):
        problems.append("a clinical setting / procedure / pill / drug packet / patient screen")
    if candidate.get("competitor_logo"):
        problems.append("a competitor's product or logo")
    if candidate.get("stock_cliche"):
        problems.append("a stock cliché in new clothes")
    return (not problems), problems


def _type_card(brief: Brief, *, alt: str, background_asset: str | None = None) -> compositor.RenderedCard:
    fields = ([TextField(text=t, font_px=fp, color=INK) for t, fp in brief.text_fields]
              or [TextField(text=brief.caption[:120], font_px=82, color=INK)])
    return compositor.composite(w=brief.canvas[0], h=brief.canvas[1], background=BRAND_INDIGO,
                                fields=fields, alt_text=alt, background_asset=background_asset)


def direct(ledger, brief: Brief, *, on_date: date, candidates: list[dict] | None = None) -> ArtResult:
    rejected, backlog = [], []

    # 1. a real photograph we own
    asset = find_cleared_asset(ledger, brief, on_date)
    if asset:
        alt = f"{brief.what_shows or brief.caption[:60]} (cleared photo {asset['id']})"
        card = _type_card(brief, alt=alt, background_asset=asset["id"])
        return ArtResult("photo", card, alt, brief, rejected, backlog)

    # 2. a real Nigerian scene with no cleared photo -> type card + a commission in the backlog. Never generate.
    if brief.is_real_scene:
        backlog.append({"commission_photo": brief.what_shows or "a real Nigerian clinical/retail scene",
                        "reason": "no cleared photograph exists; generating it would ring false to our readers"})
        alt = f"Type card: {brief.caption[:60]}"
        return ArtResult("type_card", _type_card(brief, alt=alt), alt, brief, rejected, backlog,
                         fell_back_to_type=True)

    # 3. generation, for diagrams / abstractions / objects. Look at each. Three rounds, then type.
    for i, cand in enumerate((candidates or [])[:MAX_ROUNDS]):
        ok, problems = score_candidate(cand)
        if ok:
            alt = cand.get("alt") or (brief.what_shows or brief.caption[:60])
            card = _type_card(brief, alt=alt, background_asset=cand.get("id"))
            return ArtResult("generated", card, alt, brief, rejected, backlog)
        rejected.append({"candidate": cand.get("id"), "why": problems})

    alt = f"Type card: {brief.caption[:60]}"
    return ArtResult("type_card", _type_card(brief, alt=alt), alt, brief, rejected, backlog,
                     fell_back_to_type=True)


# ── carousels: every slide regenerable on its own ────────────────────────────
def regenerate_slide(slides: list, index: int, new_slide) -> list:
    """Replace slide `index` only. No other slide is touched (a reviewer rejects one, keeps the rest)."""
    if not (0 <= index < len(slides)):
        raise IndexError(f"slide {index} out of range")
    out = list(slides)
    out[index] = new_slide
    return out
