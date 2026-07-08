"""pipeline/pack.py — assemble the weekly content pack (Floor-1 staging).

Turns a set of drafted content_items into the human's source of truth: per item,
draft the final caption, produce spec-exact media, write content_media + the
caption back to the ledger, and emit a staging index (CSV + JSON) in scheduling
order. The index is 1:1 with the content_items — that's the Floor-1 contract the
human schedules from.
"""
from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import caption as caption_mod
import media as media_mod
from model import ModelClient


@dataclass
class PackRequest:
    content_item_id: str
    platform: str
    brief: str
    scheduled_for: str                 # ISO; used to order the pack
    destination: str = ""              # page/handle; defaults to platform
    media_kind: str | None = None
    link_url: str | None = None
    src_media: str | None = None       # optional source asset to resize


@dataclass
class IndexRow:
    order: int
    platform: str
    destination: str
    recommended_time: str
    caption: str
    media_filename: str
    media_spec: str
    link_placement: str
    link_url: str | None
    status: str
    content_item_id: str


@dataclass
class PackResult:
    rows: list[IndexRow]
    index_csv: str
    index_json: str


def assemble_pack(ledger, brand_id: str, requests: list[PackRequest], *,
                  client: ModelClient, voice_text: str, out_dir: str | Path) -> PackResult:
    out_dir = Path(out_dir)
    media_dir = out_dir / "media"
    media_dir.mkdir(parents=True, exist_ok=True)
    specs = media_mod.load_specs()

    ordered = sorted(requests, key=lambda r: r.scheduled_for)
    rows: list[IndexRow] = []

    for i, req in enumerate(ordered, start=1):
        # caption (final, per-platform; link placement enforced)
        cap = caption_mod.draft_caption(
            client, platform=req.platform, brief=req.brief,
            voice_text=voice_text, link_url=req.link_url,
            specs=specs["platforms"][req.platform],
        )
        # media at exact spec
        spec = media_mod.spec_for(req.platform, req.media_kind, specs=specs)
        media_path = media_dir / f"{i:02d}_{req.platform}_{spec.name}.png"
        media_mod.ensure_media(spec, media_path,
                               src_path=Path(req.src_media) if req.src_media else None,
                               label=req.platform)
        # write back to the ledger
        ledger.add_media(req.content_item_id, media_type="image", uri=str(media_path),
                         platform_spec=spec.name, generated=req.src_media is None)
        ledger.set_draft(req.content_item_id, body=cap.text,
                         link_url=cap.link_url, link_place=cap.link_place)

        rows.append(IndexRow(
            order=i, platform=req.platform, destination=req.destination or req.platform,
            recommended_time=req.scheduled_for, caption=cap.text,
            media_filename=media_path.name, media_spec=spec.name,
            link_placement=cap.link_place, link_url=cap.link_url, status="awaiting_review",
            content_item_id=req.content_item_id,
        ))

    # the index — the human's single source of truth
    index_json = out_dir / "index.json"
    index_csv = out_dir / "index.csv"
    index_json.write_text(json.dumps([asdict(r) for r in rows], indent=2))
    with index_csv.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(asdict(rows[0]).keys()) if rows else [])
        w.writeheader()
        for r in rows:
            w.writerow(asdict(r))

    assert len(rows) == len(requests), "pack index must be 1:1 with content_items"
    return PackResult(rows=rows, index_csv=str(index_csv), index_json=str(index_json))
