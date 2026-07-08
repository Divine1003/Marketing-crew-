#!/usr/bin/env python3
"""tests/test_pipeline.py — Stream D offline acceptance (no network, no DB).

Acceptance: media match platform specs (dimensions verified); link placement set
per platform; pack index is 1:1 with content_items. Plus caption limit/link-rule
unit checks. Model calls use MockTransport; the ledger is faked.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("pipeline", "crew", "db"):
    sys.path.insert(0, str(ROOT / sub))

from model import ModelClient, MockTransport          # noqa: E402
import caption as cap_mod                              # noqa: E402
import media as media_mod                              # noqa: E402
import pack as pack_mod                                # noqa: E402

PASS = FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print(f"  ok    {name}")
    else:
        FAIL += 1; print(f"  FAIL  {name}  {detail}")


def client_returning(text: str) -> ModelClient:
    return ModelClient(transport=MockTransport([MockTransport.text(text)]))


# ── caption ──────────────────────────────────────────────────────────────────
def test_caption_limit():
    r = cap_mod.draft_caption(client_returning("word " * 100), platform="x",
                              brief="b", voice_text="v")
    check("caption: X trimmed to <=280", len(r.text) <= 281 and r.trimmed, str(len(r.text)))


def test_caption_link_rules():
    r_li = cap_mod.draft_caption(client_returning("Read more https://plural.health/x here"),
                                 platform="linkedin", brief="b", voice_text="v",
                                 link_url="https://plural.health/x")
    check("caption: LinkedIn strips body link, placement=first_comment",
          "http" not in r_li.text and r_li.link_place == "first_comment", r_li.text)

    r_x = cap_mod.draft_caption(client_returning("clinics offline-first"), platform="x",
                                brief="b", voice_text="v", link_url="https://plural.health/x")
    check("caption: X never body link (cost rule), placement=first_comment",
          "http" not in r_x.text and r_x.link_place == "first_comment")

    r_ig = cap_mod.draft_caption(client_returning("nice photo"), platform="instagram",
                                 brief="b", voice_text="v", link_url="https://plural.health/x")
    check("caption: Instagram link goes to bio", r_ig.link_place == "bio")

    r_fb = cap_mod.draft_caption(client_returning("update today"), platform="facebook",
                                 brief="b", voice_text="v", link_url="https://plural.health/x")
    check("caption: Facebook keeps link in body",
          r_fb.link_place == "body" and "https://plural.health/x" in r_fb.text)


# ── media ────────────────────────────────────────────────────────────────────
def test_media_specs_and_sizing():
    spec = media_mod.spec_for("instagram")        # default portrait
    check("media: default IG spec is portrait 1080x1350",
          (spec.name, spec.w, spec.h) == ("ig_portrait_1080x1350", 1080, 1350))

    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        gen = media_mod.ensure_media(spec, d / "gen.png")
        check("media: generated placeholder matches spec dims", media_mod.validate(gen, spec))

        src = media_mod.generate_placeholder(media_mod.MediaSpec("src", 800, 800), d / "src.png")
        out = media_mod.ensure_media(spec, d / "resized.png", src_path=src)
        check("media: resized source matches spec dims exactly", media_mod.validate(out, spec))

        x_spec = media_mod.spec_for("x")           # landscape 1600x900
        xo = media_mod.ensure_media(x_spec, d / "x.png")
        check("media: X landscape is 1600x900", media_mod.validate(xo, x_spec))


# ── pack assembly (1:1 + placement + media) ──────────────────────────────────
class FakeLedger:
    def __init__(self):
        self.media, self.drafts = [], []

    def add_media(self, item_id, **kw):
        self.media.append({"item": item_id, **kw}); return f"m-{len(self.media)}"

    def set_draft(self, item_id, **kw):
        self.drafts.append({"item": item_id, **kw})


def test_pack_assembly():
    led = FakeLedger()
    client = ModelClient(transport=_repeating("clinics going offline-first today"))
    reqs = [
        pack_mod.PackRequest("ci-1", "linkedin",  "diabetes screening tips", "2026-07-03T08:00", link_url="https://plural.health/a"),
        pack_mod.PackRequest("ci-2", "x",         "ehr uptime", "2026-07-03T09:00", link_url="https://plural.health/a"),
        pack_mod.PackRequest("ci-3", "instagram", "clinic story", "2026-07-02T12:00", link_url="https://plural.health/a"),
        pack_mod.PackRequest("ci-4", "facebook",  "opening hours", "2026-07-04T10:00", link_url="https://plural.health/a"),
    ]
    with tempfile.TemporaryDirectory() as d:
        res = pack_mod.assemble_pack(led, "BID", reqs, client=client, voice_text="voice", out_dir=d)

        check("pack: index is 1:1 with requests", len(res.rows) == len(reqs), str(len(res.rows)))
        check("pack: ordered by scheduled_for (IG first)", res.rows[0].content_item_id == "ci-3",
              res.rows[0].content_item_id)
        place = {r.platform: r.link_placement for r in res.rows}
        check("pack: link placement per platform",
              place == {"linkedin": "first_comment", "x": "first_comment",
                        "instagram": "bio", "facebook": "body"}, str(place))
        check("pack: content_media written for every item (4)", len(led.media) == 4, str(len(led.media)))
        check("pack: every media has a platform_spec",
              all(m["platform_spec"] for m in led.media))
        check("pack: caption written back for every item (4)", len(led.drafts) == 4)

        # verify a produced media file actually matches its platform spec on disk
        li_row = next(r for r in res.rows if r.platform == "linkedin")
        spec = media_mod.spec_for("linkedin")
        check("pack: on-disk LinkedIn media matches spec dims",
              media_mod.validate(Path(d) / "media" / li_row.media_filename, spec))
        check("pack: index files emitted", Path(res.index_csv).exists() and Path(res.index_json).exists())


def _repeating(text: str):
    """A transport that returns the same caption for any number of calls."""
    resp = MockTransport.text(text)

    def transport(url, headers, body):
        return dict(resp)
    return transport


def main() -> int:
    print("Stream D — pipeline offline acceptance\n")
    print("caption:"); test_caption_limit(); test_caption_link_rules()
    print("media:");   test_media_specs_and_sizing()
    print("pack:");    test_pack_assembly()
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
