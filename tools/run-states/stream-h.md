# Stream H — Art Director and the compositor (run state)

Dispatched 2026-07-15. Working repo: `c:\Users\HP\Desktop\plural-marketing-crew`.
Built Art Director + the compositor and proved them against the fake ledger (real PNGs rasterised via Pillow).

> **Stream-letter remap.** In the OLD plan Stream H was the optimizer; in the NEW plan Stream H is
> Art Director. The old run state is superseded (recoverable in git); the optimizer maps to the new
> Stream L (Analyst). §9 order puts G before H so a blocked caption never costs a carousel.

## Pre-flight (reported)

`pipeline/media.py` + `specs.yaml` exist (old build) with per-platform canvas sizes and Pillow-based
sizing. Pillow 12.3.0 is available, so contrast is truly measured and cards rasterise to real PNGs.
`crew/art_director.py` and `crew/compositor.py` are new. `prompts/art-director.md` placed **verbatim**
(one paste artifact normalised: `clichÃ©` → `cliché`).

## Done (offline, verified) — `tests/test_stream_h.py` = 16 passed, 0 failed

- **`prompts/art-director.md`** — verbatim.
- **`crew/compositor.py`** — the compositor: **code renders text, never a model.** Text fields are
  carried verbatim (₦150,000,000 stays ₦150,000,000). Contrast is the measured WCAG ratio (≥ 4.5),
  not eyeballed; nothing smaller than 28px on a 1080 canvas; an image with no alt text is invalid.
  `render_png` rasterises a real PNG via Pillow.
- **`crew/art_director.py`** — the agent, following look.md:
  - **Source order:** a cleared Drive photograph first, then type, then generation (diagrams /
    abstractions / objects). An unknown-rights asset or a person-without-release **does not exist**
    to it (the Stream-B `may_use_asset` gate).
  - **A real Nigerian scene with no cleared photo is NOT generated** — it becomes a type card plus a
    backlog entry to commission the photograph. This is the honesty rule: a generated Nigerian
    counter rings false to readers who work in that room.
  - **Three rounds, then a type card.** Each generated candidate is scored against look.md (person
    without release, clinical setting, competitor logo, stock cliché); after three failures it falls
    back to type.
  - **Carousels:** `regenerate_slide` replaces one slide only, no shared mutation — a reviewer rejects
    slide three and keeps the rest.
  - Never draws text (words are composited fields), never posts, never writes canon (proposes).
- Full offline gate → ALL SUITES PASSED (Art Director 16; A 67, B 33, C 23, D 15, E 18, F 21, G 19, + prior).

## §8 "done when" — status

- [x] a caption containing ₦150,000,000 renders with the exact figure — verified (verbatim field + real PNG).
- [x] contrast is measured, not eyeballed — verified (WCAG ratio; a low-contrast field is caught).
- [x] a carousel slide regenerates without touching the others — verified.
- [x] a Nigerian clinical scene with no cleared photo returns a type card and a backlog entry — verified.

## PENDING / flagged

- **Real generation** (the 3–5 image candidates) is the image-provider's job — decisions.md §6 locks
  vector-first (Recraft) + a raster escape hatch (FLUX.2 Pro), which need Track 0's provider account.
  Candidates are supplied/mocked here; the scoring, source order, fallback and compositing are proven.
- **Real Drive search** (cleared folders) needs the shared drive + service account from Track 0; the
  fake exercises the rights gate on fixture assets.
- `render_png` uses whatever font it finds (arial/DejaVu/Pillow default); the composited text DATA is
  exact regardless of the font glyphs available.
