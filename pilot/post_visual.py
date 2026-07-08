"""pilot/post_visual.py — Claude-designed social tiles (HTML/CSS), one per post.

Claude designs the visual as HTML/CSS (not a raster AI image): a branded 1080x1080
tile carrying the post's pillar eyebrow + hook headline, in Plural's palette, with the
logo lockup and platform tag. render_gallery() writes a single reviewable page of all
tiles; export_pngs() optionally rasterises each tile to a 1080px PNG if a renderer
(wkhtmltoimage) is on the machine — otherwise the HTML tiles are the deliverable.

Three variants rotate for feed variety: indigo, light, and cyan-diagonal.
"""
from __future__ import annotations

import base64
import shutil
import subprocess
import tempfile
from pathlib import Path

TILE = 1080
_ASSETS = Path(__file__).resolve().parent / "assets"

PLATFORM_LABEL = {"linkedin": "LinkedIn", "x": "X", "instagram": "Instagram", "facebook": "Facebook"}


def _logo_uri(logo_path: str | None) -> str:
    p = Path(logo_path) if logo_path else (_ASSETS / "plural_logo.png")
    try:
        return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode()
    except Exception:
        return ""


def _white_uri() -> str:
    for name in ("plural_logo_white.png", "plural_logo.png"):
        p = _ASSETS / name
        if p.exists():
            return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode()
    return ""


def _esc(s: str) -> str:
    import html as _h
    return _h.escape(s or "")


_CSS = """
  :root { --brand:#0B0C7D; --accent:#5FD9FA; --btn:#4392F5; }
  * { box-sizing:border-box; margin:0; padding:0; }
  .tile { width:1080px; height:1080px; position:relative; overflow:hidden;
    font-family:"Segoe UI",system-ui,-apple-system,Arial,sans-serif; }
  .tile .pad { position:absolute; inset:0; padding:96px 88px; }
  .eyebrow { font-size:30px; font-weight:700; letter-spacing:.14em; text-transform:uppercase; }
  .headline { font-size:82px; font-weight:800; line-height:1.06; margin-top:26px; max-width:900px; }
  .logo-img { position:absolute; left:88px; bottom:92px; height:74px; }
  .wordmark { position:absolute; left:88px; bottom:96px; font-size:46px; font-weight:800; }
  .v1 .wordmark { color:var(--brand); }
  .v0 .wordmark, .v2 .wordmark { color:#fff; }
  .platform { position:absolute; right:88px; bottom:100px; font-size:28px; font-weight:700;
    padding:12px 24px; border-radius:40px; }
  .blob { position:absolute; border-radius:50%; opacity:.16; }
  /* variant: indigo */
  .v0 { background:var(--brand); color:#fff; }
  .v0 .eyebrow { color:var(--accent); }
  .v0 .platform { background:var(--accent); color:var(--brand); }
  .v0 .blob { width:620px; height:620px; right:-180px; bottom:-220px; background:var(--accent); }
  /* variant: light */
  .v1 { background:#F3F5FC; color:var(--brand); }
  .v1 .eyebrow { color:var(--btn); }
  .v1 .headline { color:var(--brand); }
  .v1 .platform { background:var(--brand); color:#fff; }
  .v1 .rule { width:120px; height:12px; background:var(--accent); border-radius:8px; margin-top:30px; }
  /* variant: cyan diagonal */
  .v2 { background:var(--brand); color:#fff; }
  .v2 .eyebrow { color:var(--accent); }
  .v2 .platform { background:#fff; color:var(--brand); }
  .v2 .diag { position:absolute; width:160%; height:340px; background:var(--accent); opacity:.20;
    transform:rotate(-18deg); left:-30%; top:38%; }
"""


def tile_html(entry, *, brand: str, logo_full: str, logo_white: str, variant: int) -> str:
    v = variant % 3
    eyebrow = _esc(entry.pillar or brand)
    headline = _esc(entry.hook or entry.topic or "")
    platform = _esc(PLATFORM_LABEL.get(entry.platform, entry.platform))
    logo_uri = logo_white if v in (0, 2) else logo_full     # white on dark, full-colour on light
    logo = f'<img class="logo-img" src="{logo_uri}" alt="{_esc(brand)}">' if logo_uri \
        else '<span class="wordmark">Plural</span>'
    deco = {0: '<div class="blob"></div>', 1: '', 2: '<div class="diag"></div>'}[v]
    rule = '<div class="rule"></div>' if v == 1 else ''
    return (f'<div class="tile v{v}">{deco}<div class="pad">'
            f'<div class="eyebrow">{eyebrow}</div>'
            f'<div class="headline">{headline}</div>{rule}'
            f'</div>{logo}<span class="platform">{platform}</span></div>')


def render_gallery(entries, path, *, brand: str = "Plural Health", logo_path: str | None = None) -> str:
    full = _logo_uri(logo_path); white = _white_uri()
    thumbs = []
    for i, e in enumerate(entries):
        inner = tile_html(e, brand=brand, logo_full=full, logo_white=white, variant=i)
        thumbs.append(f'<figure class="thumb"><div class="scale">{inner}</div>'
                      f'<figcaption>{_esc(e.date)} · {_esc(PLATFORM_LABEL.get(e.platform, e.platform))}</figcaption></figure>')
    doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(brand)} — Post Visuals</title>
<style>{_CSS}
  body {{ margin:0; background:#EDEFF6; font-family:"Segoe UI",system-ui,Arial,sans-serif; color:#1A1C22; }}
  header {{ background:#0B0C7D; color:#fff; padding:16px 28px; border-bottom:4px solid #5FD9FA;
    font-weight:700; font-size:18px; }}
  main {{ max-width:1180px; margin:0 auto; padding:24px 20px 60px;
    display:grid; grid-template-columns:repeat(auto-fill,minmax(300px,1fr)); gap:20px; }}
  .thumb {{ margin:0; }}
  .scale {{ width:300px; height:300px; overflow:hidden; border-radius:14px;
    box-shadow:0 2px 10px rgba(11,12,125,.12); }}
  .scale .tile {{ transform:scale(.2778); transform-origin:top left; }}
  figcaption {{ font-size:12px; color:#5B626B; margin-top:8px; }}
</style></head>
<body><header>{_esc(brand)} — Post Visuals (Claude-designed)</header>
<main>{"".join(thumbs)}</main></body></html>"""
    path = str(path)
    Path(path).write_text(doc, encoding="utf-8")
    return path


def export_pngs(entries, out_dir, *, brand: str = "Plural Health", logo_path: str | None = None) -> int:
    """Rasterise each tile to a 1080px PNG if wkhtmltoimage is available. Returns
    the number written (0 if no renderer)."""
    tool = shutil.which("wkhtmltoimage")
    if not tool:
        return 0
    full = _logo_uri(logo_path); white = _white_uri()
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    n = 0
    for i, e in enumerate(entries):
        page = (f'<!doctype html><meta charset="utf-8"><style>{_CSS}'
                f'body{{margin:0}}</style>{tile_html(e, brand=brand, logo_full=full, logo_white=white, variant=i)}')
        with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as fh:
            fh.write(page); src = fh.name
        dst = out_dir / f"{i+1:02d}_{e.platform}.png"
        try:
            subprocess.run([tool, "--width", str(TILE), "--height", str(TILE), "--quality", "92",
                            src, str(dst)], check=True, capture_output=True, timeout=60)
            n += 1
        except Exception:
            pass
    return n
