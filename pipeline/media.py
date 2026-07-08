"""pipeline/media.py — per-platform media sizing & validation.

The pipeline's job is to hand the human assets at EXACT platform dimensions so
there's no resizing at schedule time. Real image generation is a pluggable hook
(GPU/image-API, deferred per the locked decision); the PlaceholderGenerator
produces dimension-correct stand-ins so the rest of the pipeline — sizing,
validation, content_media writes, the pack index — is exercised end to end now.

Video assembly from Drive footage is explicitly deferred (OpenCV/FFmpeg micro-
service); this module is images-only for v1.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

try:
    from PIL import Image, ImageDraw
    _HAVE_PIL = True
except ModuleNotFoundError:  # pragma: no cover
    _HAVE_PIL = False

HERE = Path(__file__).resolve().parent


def load_specs() -> dict:
    return yaml.safe_load((HERE / "specs.yaml").read_text())


@dataclass
class MediaSpec:
    name: str
    w: int
    h: int


def spec_for(platform: str, kind: str | None = None, specs: dict | None = None) -> MediaSpec:
    specs = specs or load_specs()
    p = specs["platforms"][platform]
    kind = kind or specs["default_media_kind"][platform]
    s = p["media"][kind]
    return MediaSpec(name=s["name"], w=s["w"], h=s["h"])


def _require_pil():
    if not _HAVE_PIL:
        raise RuntimeError("Pillow required for media ops: pip install Pillow")


def generate_placeholder(spec: MediaSpec, out_path: Path, label: str | None = None) -> Path:
    """Dimension-correct stand-in for a generated image."""
    _require_pil()
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (spec.w, spec.h), (22, 26, 32))
    d = ImageDraw.Draw(img)
    text = label or spec.name
    d.rectangle([8, 8, spec.w - 8, spec.h - 8], outline=(90, 100, 110), width=2)
    d.text((20, 20), f"{text}\n{spec.w}x{spec.h}", fill=(220, 224, 228))
    img.save(out_path, "PNG")
    return out_path


def resize_to_spec(src_path: Path, spec: MediaSpec, out_path: Path) -> Path:
    """Cover-resize + center-crop a source asset to exact spec dimensions."""
    _require_pil()
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.open(src_path).convert("RGB")
    scale = max(spec.w / img.width, spec.h / img.height)
    img = img.resize((round(img.width * scale), round(img.height * scale)))
    left = (img.width - spec.w) // 2
    top = (img.height - spec.h) // 2
    img.crop((left, top, left + spec.w, top + spec.h)).save(out_path, "PNG")
    return out_path


def validate(path: Path, spec: MediaSpec) -> bool:
    _require_pil()
    with Image.open(path) as img:
        return img.size == (spec.w, spec.h)


def ensure_media(spec: MediaSpec, out_path: Path, src_path: Path | None = None,
                 label: str | None = None) -> Path:
    """Produce a spec-correct asset (resize a source, or generate a placeholder),
    then assert its dimensions. Raises if the result doesn't match the spec."""
    out = resize_to_spec(src_path, spec, out_path) if src_path else generate_placeholder(spec, out_path, label)
    if not validate(out, spec):
        raise AssertionError(f"media {out} does not match spec {spec.name} ({spec.w}x{spec.h})")
    return out
