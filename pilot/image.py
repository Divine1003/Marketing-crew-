"""pilot/image.py — one image per post, pluggable.

Claude/your subscription generate text, not images, so real AI visuals need a
separate image API. This module makes that a config choice:

  • PlaceholderProvider (default, free): a clean branded card (platform · pillar ·
    hook) rendered with Pillow — proves the pipeline and shows layout at no cost.
  • OpenAIProvider (opt-in): real AI images via the OpenAI images API. Set
    IMAGE_PROVIDER=openai and OPENAI_API_KEY.

Standard 1200x675 (16:9). image_prompt() builds a safe, on-brand prompt from the
post (never clinical/health-advice imagery).
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Protocol, runtime_checkable

SIZE = (1200, 675)
_BRAND_BG = (22, 26, 32)
_ACCENT = (47, 107, 196)
_INK = (231, 233, 236)
_MUTED = (150, 156, 166)


@runtime_checkable
class ImageProvider(Protocol):
    def generate(self, *, prompt: str, platform: str, pillar: str, hook: str,
                 out_path: str | Path) -> str: ...


def _font(size: int):
    from PIL import ImageFont
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\arial.ttf"):
        try:
            if os.path.exists(p):
                return ImageFont.truetype(p, size)
        except Exception:
            pass
    return ImageFont.load_default()


def _wrap(draw, text: str, font, max_w: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines[:4]


class PlaceholderProvider:
    """Branded card image — free, offline, deterministic."""

    def __init__(self, brand: str = "Plural Health"):
        self.brand = brand

    def generate(self, *, prompt: str, platform: str, pillar: str, hook: str,
                 out_path: str | Path) -> str:
        from PIL import Image, ImageDraw
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        img = Image.new("RGB", SIZE, _BRAND_BG)
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, SIZE[0], 8], fill=_ACCENT)
        d.text((48, 44), self.brand, font=_font(34), fill=_INK)
        d.text((48, 92), f"{platform.upper()}  ·  {pillar}", font=_font(22), fill=_ACCENT)
        y = 180
        for line in _wrap(d, hook or pillar, _font(40), SIZE[0] - 96):
            d.text((48, y), line, font=_font(40), fill=_INK)
            y += 56
        d.text((48, SIZE[1] - 52), "draft visual — replace with final creative",
               font=_font(18), fill=_MUTED)
        img.save(out_path, "PNG")
        return str(out_path)


class OpenAIProvider:  # pragma: no cover - network + key
    """Real AI images via the OpenAI images API (gpt-image-1)."""

    def __init__(self, model: str = "gpt-image-1", size: str = "1536x1024"):
        self.model, self.size = model, size

    def generate(self, *, prompt: str, platform: str, pillar: str, hook: str,
                 out_path: str | Path) -> str:
        import base64
        try:
            import requests
        except ModuleNotFoundError as e:
            raise RuntimeError("pip install requests for the OpenAI image provider") from e
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise RuntimeError("set OPENAI_API_KEY to use IMAGE_PROVIDER=openai")
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        r = requests.post("https://api.openai.com/v1/images/generations",
                          headers={"Authorization": f"Bearer {key}"},
                          json={"model": self.model, "prompt": prompt, "size": self.size, "n": 1},
                          timeout=120).json()
        b64 = r["data"][0]["b64_json"]
        out_path.write_bytes(base64.b64decode(b64))
        return str(out_path)


def build_provider(name: str | None = None, brand: str = "Plural Health") -> ImageProvider:
    name = (name or os.environ.get("IMAGE_PROVIDER") or "placeholder").lower()
    if name == "openai":
        return OpenAIProvider()
    return PlaceholderProvider(brand=brand)


def image_prompt(pillar: str, topic: str, platform: str, brand: str = "Plural Health") -> str:
    return (f"Professional, modern marketing visual for {brand}, a Nigerian health-tech "
            f"company. Theme: {pillar}. Concept: {topic}. Clean, editorial, on-brand blue "
            f"palette, suitable for {platform}. No text overlay, no clinical or medical "
            f"advice imagery, no logos.")
