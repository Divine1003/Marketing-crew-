"""pipeline/caption.py — final, per-platform captions (not generic drafts).

Drafts through the Stream-B model seam (role='draft') with brand voice injected
and the platform's hard constraints applied as post-processing the model can't be
trusted to honour: enforce the char limit, and strip body links where the
platform's rule forbids them (X/LinkedIn/IG), setting link_place accordingly so
the human never has to fix placement.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from model import CallOptions, ModelClient

HERE = Path(__file__).resolve().parent
_URL = re.compile(r"https?://\S+")


def load_specs() -> dict:
    return yaml.safe_load((HERE / "specs.yaml").read_text())


@dataclass
class CaptionResult:
    platform: str
    text: str
    link_place: str            # body | first_comment | bio | none
    link_url: str | None
    trimmed: bool


def strip_urls(text: str) -> str:
    return _URL.sub("", text).replace("  ", " ").strip()


def enforce_limit(text: str, limit: int) -> tuple[str, bool]:
    if len(text) <= limit:
        return text, False
    cut = text[:limit]
    if " " in cut:
        cut = cut[: cut.rfind(" ")]
    return cut.rstrip(" .,") + "…", True


def _system(platform: str, specs: dict, voice_text: str) -> str:
    limit = specs["caption_limit"]
    placement = specs["link_placement"]
    link_rule = ("You may include the link in the post body."
                 if placement == "body" else
                 f"Do NOT put any link in the body; the link goes in the {placement.replace('_', ' ')}.")
    return (
        f"{voice_text}\n\n"
        f"Write ONE final {platform} caption, ready to post. Sentence case. "
        f"Stay under {limit} characters. {link_rule} "
        f"No hashtags-stuffing; at most two relevant hashtags. Output only the caption text."
    )


def draft_caption(client: ModelClient, *, platform: str, brief: str,
                  voice_text: str, link_url: str | None = None,
                  specs: dict | None = None) -> CaptionResult:
    specs = specs or load_specs()["platforms"][platform]
    resp = client.complete(
        role="draft",
        system=_system(platform, specs, voice_text),
        messages=[{"role": "user", "content": [{"type": "text", "text": brief}]}],
        options=CallOptions(prompt_caching=True, max_tokens=512),
    )
    text = resp.text.strip()
    placement = specs["link_placement"]

    if link_url and placement == "body":
        link_place = "body"
        if link_url not in text:
            text = f"{text}\n{link_url}"
    elif link_url:
        link_place = placement                  # first_comment / bio
        text = strip_urls(text)                  # enforce: no body link
    else:
        link_place = "none"
        text = strip_urls(text)

    text, trimmed = enforce_limit(text, specs["caption_limit"])
    return CaptionResult(platform=platform, text=text, link_place=link_place,
                         link_url=link_url, trimmed=trimmed)
