#!/usr/bin/env python3
"""tests/test_stream_h.py — Art Director + compositor (Stream H) offline acceptance.

§8 done-when: a caption containing ₦150,000,000 renders with the exact figure; contrast is measured,
not eyeballed; a carousel slide regenerates without touching the others; a request for a Nigerian
clinical scene with no cleared photograph returns a type card and a backlog entry.
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("crew", "tests/fakes", "tests/fixtures", "db"):
    sys.path.insert(0, str(ROOT / sub))

import compositor
import art_director as ad
from compositor import TextField, composite, contrast_ratio, render_png
from art_director import Brief, direct, regenerate_slide, BRAND_INDIGO, INK
from fake_ledger import FakeLedger

PASS = FAIL = 0
ON = date(2026, 7, 15)
LED = FakeLedger()
SCRATCH = Path(r"C:\Users\HP\AppData\Local\Temp\claude\c--Users-HP-Desktop-plural-marketing-crew\f5f63ca4-0f03-439c-bc3c-159e67b76dca\scratchpad")


def ck(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print(f"  ok    {name}")
    else:
        FAIL += 1; print(f"  FAIL  {name}  {detail}")


# ── done-when 1: the exact figure renders (code composites text, no model) ───
def test_exact_figure():
    field = TextField(text="Hospitals handled ₦150,000,000 across the platform.", font_px=48, color=INK)
    card = composite(w=1080, h=1080, background=BRAND_INDIGO, fields=[field], alt_text="Type card of the figure")
    ck("compositor: the exact figure ₦150,000,000 is carried verbatim",
       "₦150,000,000" in card.fields[0].text and card.valid)
    out = render_png(card, SCRATCH / "h_figure.png")
    ck("compositor: a real PNG is rasterised", Path(out).exists() and Path(out).stat().st_size > 0)


# ── done-when 2: contrast is measured, not eyeballed ─────────────────────────
def test_contrast_measured():
    ck("contrast: white on brand indigo is measured and passes",
       contrast_ratio(INK, BRAND_INDIGO) >= 4.5, f"{contrast_ratio(INK, BRAND_INDIGO):.2f}")
    low = composite(w=1080, h=1080, background=BRAND_INDIGO,
                    fields=[TextField(text="low contrast", font_px=48, color=(40, 42, 130))],
                    alt_text="x")
    ck("contrast: a low-contrast field is caught (measured, not eyeballed)",
       low.valid is False and any("contrast" in p for p in low.problems))
    small = composite(w=1080, h=1080, background=BRAND_INDIGO,
                      fields=[TextField(text="tiny", font_px=20, color=INK)], alt_text="x")
    ck("size: text below 28px on a 1080 canvas is caught", any("below the 28px" in p for p in small.problems))
    none = composite(w=1080, h=1080, background=BRAND_INDIGO, fields=[TextField("hi", 48, INK)], alt_text="")
    ck("alt: an image without alt text is unfinished", none.valid is False and any("alt text" in p for p in none.problems))


# ── done-when 3: a carousel slide regenerates without touching the others ─────
def test_carousel_independence():
    slides = ["promise", "point", "old-slide-3", "payoff"]
    out = regenerate_slide(slides, 2, "new-slide-3")
    ck("carousel: only the targeted slide changed",
       out[2] == "new-slide-3" and out[0] == "promise" and out[1] == "point" and out[3] == "payoff")
    ck("carousel: the original list is untouched (no shared mutation)", slides[2] == "old-slide-3")


# ── done-when 4: Nigerian clinical scene, no cleared photo -> type + backlog ──
def test_clinical_scene_falls_back_to_type():
    brief = Brief(caption="How a Kano pharmacy keeps stock", is_real_scene=True, prefer_assets=[],
                  what_shows="a real Nigerian pharmacy counter")
    res = direct(LED, brief, on_date=ON)
    ck("scene: no cleared photo -> a type card, not a generated scene",
       res.kind == "type_card" and res.fell_back_to_type is True)
    ck("scene: a photograph is added to the backlog to commission",
       any("commission_photo" in b for b in res.backlog))


# ── source order + rights gate + three rounds ────────────────────────────────
def test_source_order_and_rights():
    photo = direct(LED, Brief(caption="A real counter", prefer_assets=["asset-cleared"]), on_date=ON)
    ck("source: a cleared photo is used first", photo.kind == "photo")
    unknown = direct(LED, Brief(caption="x", prefer_assets=["asset-unknown"]), on_date=ON)
    ck("rights: an unknown-rights asset does not exist to Art Director", unknown.kind != "photo")
    person = direct(LED, Brief(caption="x", prefer_assets=["asset-person-norelease"]), on_date=ON)
    ck("rights: a person without a release does not exist to Art Director", person.kind != "photo")


def test_three_rounds_then_type():
    bad = [{"id": f"g{i}", "clinical": True} for i in range(5)]
    res = direct(LED, Brief(caption="a diagram of data flow"), on_date=ON, candidates=bad)
    ck("rounds: after three failed candidates, fall back to a type card",
       res.kind == "type_card" and res.fell_back_to_type and len(res.rejected) == 3)
    good = direct(LED, Brief(caption="a diagram", text_fields=[("Records that follow the patient", 60)]),
                  on_date=ON, candidates=[{"id": "g-ok", "clinical": False, "alt": "an abstract data-flow diagram"}])
    ck("rounds: a clean generated candidate is used", good.kind == "generated")
    ck("never-draw-text: the words live in composited fields, not in the artwork",
       good.card.fields and good.card.fields[0].text == "Records that follow the patient")


def main() -> int:
    print("Stream H (Art Director + compositor) — offline acceptance\n")
    print("exact figure:");        test_exact_figure()
    print("contrast measured:");   test_contrast_measured()
    print("carousel independence:"); test_carousel_independence()
    print("clinical scene -> type:"); test_clinical_scene_falls_back_to_type()
    print("source order + rights:"); test_source_order_and_rights()
    print("three rounds:");        test_three_rounds_then_type()
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
