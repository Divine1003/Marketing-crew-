"""surfaces/pack_index/build.py — the Floor-1 staging runbook.

Renders the pack's staging index into a single HTML page the human works from:
per row, the copy-ready caption, the spec-sized media filename, and an explicit
link-placement instruction (first comment / bio / body) so nothing is guessed at
post time. Publishing stays manual via native composers; this is the runbook,
not a poster.

Visual tokens match dashboard/design-mockup.html so the surface is coherent with
the ops console (Stream G).
"""
from __future__ import annotations

import html
import json
from pathlib import Path

_STATUS_TONE = {
    "drafted": "muted", "awaiting_review": "accent", "approved": "good",
    "scheduled": "accent", "killed": "bad", "posted": "good", "expired": "muted",
}


def link_instruction(placement: str, url: str | None) -> str:
    if not url or placement == "none":
        return "No link for this post."
    if placement == "body":
        return f"Link is in the caption body: {url}"
    if placement == "first_comment":
        return f"After posting, add this as the FIRST comment: {url}"
    if placement == "bio":
        return f"Make sure this link is in the page bio: {url}"
    return f"Link ({placement}): {url}"


def _chip(label: str, value) -> str:
    return f'<span class="chip"><b>{value}</b> {html.escape(str(label))}</span>'


def _card(row: dict) -> str:
    status = row.get("status", "awaiting_review")
    tone = _STATUS_TONE.get(status, "muted")
    cap = html.escape(row.get("caption", ""))
    instr = html.escape(link_instruction(row.get("link_placement", "none"), row.get("link_url")))
    plat = html.escape(row.get("platform", ""))
    dest = html.escape(str(row.get("destination", plat)))
    when = html.escape(str(row.get("recommended_time", "")))
    return f"""
    <article class="card">
      <div class="card-top">
        <span class="ord">#{row.get('order','')}</span>
        <span class="badge">{plat}</span>
        <span class="dest">{dest}</span>
        <span class="when">{when}</span>
        <span class="pill {tone}">{html.escape(status.replace('_',' '))}</span>
      </div>
      <div class="cap-wrap">
        <pre class="cap" id="cap-{row.get('order','')}">{cap}</pre>
        <button class="copy" data-target="cap-{row.get('order','')}">copy</button>
      </div>
      <div class="meta">
        <span class="m"><span class="k">media</span> {html.escape(row.get('media_filename',''))} <span class="spec">{html.escape(row.get('media_spec',''))}</span></span>
        <span class="m link"><span class="k">link</span> {instr}</span>
      </div>
      <div class="run"><span>drafted</span><span>→ approved</span><span>→ scheduled</span><span>→ posted (native composer)</span></div>
    </article>"""


def build_runbook(rows: list[dict], *, brand: str = "Plural Health",
                  pack_label: str = "this week", out_dir: str | Path = ".") -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = sorted(rows, key=lambda r: r.get("order", 0))

    awaiting = sum(1 for r in rows if r.get("status") == "awaiting_review")
    by_plat: dict[str, int] = {}
    for r in rows:
        by_plat[r["platform"]] = by_plat.get(r["platform"], 0) + 1

    chips = _chip("items", len(rows)) + _chip("awaiting review", awaiting)
    chips += "".join(_chip(p, n) for p, n in sorted(by_plat.items()))
    cards = "".join(_card(r) for r in rows)

    html_doc = _TEMPLATE.format(
        brand=html.escape(brand), label=html.escape(pack_label),
        chips=chips, cards=cards, n=len(rows),
    )
    path = out_dir / "runbook.html"
    path.write_text(html_doc)
    # machine-readable index alongside the human page
    (out_dir / "runbook-index.json").write_text(json.dumps(rows, indent=2))
    return {"path": str(path), "total": len(rows), "awaiting_review": awaiting,
            "by_platform": by_plat}


_TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{brand} — content pack runbook</title>
<style>
  :root {{
    --bg:#eef0f2; --ink:#161a20; --muted:#5b626b; --line:rgba(20,24,30,.11);
    --accent:#2f6bc4; --accent-bg:rgba(58,123,213,.12);
    --good:#157a59; --good-bg:rgba(92,207,166,.18);
    --warn:#9a6608; --bad:#b23222; --bad-bg:rgba(210,64,47,.13);
    --sans:"Inter",system-ui,sans-serif; --disp:"Space Grotesk",system-ui,sans-serif;
    --mono:"IBM Plex Mono",ui-monospace,monospace;
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--ink); font-family:var(--sans); line-height:1.5; }}
  header {{ padding:28px 22px 14px; border-bottom:1px solid var(--line); }}
  h1 {{ font-family:var(--disp); font-size:22px; margin:0 0 4px; }}
  .sub {{ color:var(--muted); font-size:13px; }}
  .chips {{ display:flex; flex-wrap:wrap; gap:8px; margin-top:14px; }}
  .chip {{ font-size:12px; background:#fff; border:1px solid var(--line); border-radius:999px; padding:4px 10px; color:var(--muted); }}
  .chip b {{ color:var(--ink); }}
  .how {{ font-size:12.5px; color:var(--muted); padding:12px 22px; border-bottom:1px solid var(--line); }}
  main {{ padding:18px 22px 60px; display:grid; gap:14px; max-width:860px; }}
  .card {{ background:#fff; border:1px solid var(--line); border-radius:14px; padding:14px 16px; }}
  .card-top {{ display:flex; align-items:center; gap:10px; flex-wrap:wrap; font-size:13px; }}
  .ord {{ font-family:var(--mono); color:var(--muted); }}
  .badge {{ font-family:var(--mono); font-size:11px; text-transform:uppercase; letter-spacing:.04em;
            background:var(--accent-bg); color:var(--accent); padding:2px 8px; border-radius:6px; }}
  .dest {{ font-weight:600; }}
  .when {{ color:var(--muted); margin-left:auto; font-variant-numeric:tabular-nums; }}
  .pill {{ font-size:11px; padding:2px 9px; border-radius:999px; text-transform:capitalize; }}
  .pill.accent {{ background:var(--accent-bg); color:var(--accent); }}
  .pill.good {{ background:var(--good-bg); color:var(--good); }}
  .pill.bad {{ background:var(--bad-bg); color:var(--bad); }}
  .pill.muted {{ background:#eceef0; color:var(--muted); }}
  .cap-wrap {{ position:relative; margin:12px 0 10px; }}
  pre.cap {{ font-family:var(--sans); white-space:pre-wrap; margin:0; background:#f6f7f8;
             border:1px solid var(--line); border-radius:10px; padding:12px 14px; font-size:14px; }}
  .copy {{ position:absolute; top:8px; right:8px; font-size:11px; font-family:var(--mono);
           border:1px solid var(--line); background:#fff; border-radius:6px; padding:3px 8px; cursor:pointer; }}
  .copy.done {{ color:var(--good); border-color:var(--good); }}
  .meta {{ display:grid; gap:5px; font-size:12.5px; color:var(--muted); }}
  .meta .k {{ font-family:var(--mono); font-size:10.5px; text-transform:uppercase; letter-spacing:.05em;
              color:var(--muted); margin-right:8px; }}
  .meta .spec {{ font-family:var(--mono); color:var(--accent); }}
  .meta .link {{ color:var(--ink); }}
  .run {{ display:flex; gap:8px; flex-wrap:wrap; margin-top:11px; padding-top:10px;
          border-top:1px dashed var(--line); font-size:11.5px; color:var(--muted); }}
  footer {{ padding:18px 22px; color:var(--muted); font-size:12px; border-top:1px solid var(--line); }}
</style></head>
<body>
  <header>
    <h1>{brand} — weekly content pack</h1>
    <div class="sub">Pack: {label} · {n} items · review, then post manually via each platform's native composer.</div>
    <div class="chips">{chips}</div>
  </header>
  <div class="how">Floor-1: nothing posts automatically. Review each row, approve or kill (killed rows keep a reason),
    set a schedule time, then post from the native composer and mark posted. Link placement is per-platform — follow the link line on each card.</div>
  <main>{cards}</main>
  <footer>Generated by the Plural marketing crew · staging only · status round-trips into the ledger.</footer>
  <script>
    document.querySelectorAll('.copy').forEach(function(b){{
      b.addEventListener('click', function(){{
        var el = document.getElementById(b.dataset.target);
        navigator.clipboard.writeText(el.textContent).then(function(){{
          b.textContent='copied'; b.classList.add('done');
          setTimeout(function(){{ b.textContent='copy'; b.classList.remove('done'); }}, 1400);
        }});
      }});
    }});
  </script>
</body></html>"""
