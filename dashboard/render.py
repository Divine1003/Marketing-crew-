"""dashboard/render.py — render the console view-model into a live HTML page.

Takes the dict from console_data.assemble()/from_ledger() and produces
console.html: the desktop monitor. Styled with the same tokens as
design-mockup.html. Read-only — actions live on F's mobile bot.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

_TONE = {"ahead": "good", "on_track": "accent", "behind": "warn", "breach": "bad"}


def _fmt(v) -> str:
    if isinstance(v, float):
        return f"{v:.3f}".rstrip("0").rstrip(".") if v < 1 else f"{v:,.0f}"
    return f"{v:,}" if isinstance(v, int) else str(v)


def _score_card(s: dict) -> str:
    tone = _TONE.get(s["status"], "muted")
    plat = s["platform"] or "group"
    pct = min(s.get("pct", 0) or 0, 1.5)
    guard = '<span class="guard">guardrail</span>' if s.get("is_guardrail") else ""
    return f"""
    <div class="score {tone}">
      <div class="s-top"><span class="metric">{html.escape(s['metric'])}</span>
        <span class="plat">{html.escape(plat)}</span>{guard}</div>
      <div class="s-val">{_fmt(s['actual'])}<span class="t"> / {_fmt(s['target'])}</span></div>
      <div class="bar"><i style="width:{min(pct/1.5*100,100):.0f}%"></i></div>
      <div class="s-status {tone}">{html.escape(s['status'].replace('_',' '))}</div>
    </div>"""


def _attention(a: dict) -> str:
    cls = "over" if a.get("over_sla") else ""
    mins = a.get("minutes_waiting")
    wait = f"{mins} min" if mins is not None else "—"
    return f"""<li class="att {cls}"><span class="badge">{html.escape(a.get('platform') or '—')}</span>
      <span class="k">{html.escape(a.get('kind') or '')}</span>
      <span class="lane">{html.escape(a.get('lane') or '')}</span>
      <span class="wait">waiting {wait}</span></li>"""


def _activity(e: dict) -> str:
    return (f"<li><span class='ev'>{html.escape(str(e.get('event_type','')))}</span> "
            f"<span class='who'>{html.escape(str(e.get('actor','')))}</span> "
            f"<span class='pl'>{html.escape(str(e.get('platform') or ''))}</span> "
            f"<span class='at'>{html.escape(str(e.get('at','')))}</span></li>")


def _impact(i: dict) -> str:
    return (f"<li><span class='pl'>{html.escape(str(i.get('platform') or ''))}</span> "
            f"<b>{i.get('engagement',0):,}</b> eng · {i.get('reach',0):,} reach</li>")


def build_console(vm: dict, *, brand: str = "Plural Health", out_dir: str | Path = ".") -> str:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    scores = "".join(_score_card(s) for s in vm.get("scoreboard", []))
    att = vm.get("attention", [])
    hero = att[0] if att and att[0].get("over_sla") else None
    hero_html = (f"<div class='hero'>SLA breach · {html.escape(hero.get('platform') or '')} "
                 f"{html.escape(hero.get('kind') or '')} waiting {hero.get('minutes_waiting')} min</div>"
                 if hero else "<div class='hero ok'>No SLA breaches</div>")
    att_html = "".join(_attention(a) for a in att) or "<li class='empty'>nothing awaiting review</li>"
    hitl = vm.get("hitl", {})
    act = "".join(_activity(e) for e in vm.get("activity", [])) or "<li class='empty'>no activity yet</li>"
    imp = "".join(_impact(i) for i in vm.get("impact", [])) or "<li class='empty'>no performance data yet</li>"

    doc = _TEMPLATE.format(
        brand=html.escape(brand), generated=html.escape(str(vm.get("generated_at", ""))),
        scores=scores, hero=hero_html, attention=att_html, activity=act, impact=imp,
        avg_appr=hitl.get("avg_approval_seconds") if hitl.get("avg_approval_seconds") is not None else "—",
        kill=hitl.get("kill_rate", 0), edit=hitl.get("edit_rate", 0), reviewed=hitl.get("reviewed", 0),
    )
    path = out_dir / "console.html"
    path.write_text(doc)
    (out_dir / "console-data.json").write_text(json.dumps(vm, indent=2, default=str))
    return str(path)


_TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{brand} — ops console</title>
<style>
  :root {{ --bg:#0e1116; --panel:#161a20; --ink:#e7e9ec; --muted:#969ca6;
    --line:rgba(255,255,255,.09); --accent:#7aa9e8; --accent-bg:rgba(58,123,213,.17);
    --good:#5ccfa6; --good-bg:rgba(92,207,166,.15); --warn:#e6ad4e; --warn-bg:rgba(207,138,19,.17);
    --bad:#e8786a; --bad-bg:rgba(210,64,47,.20);
    --sans:"Inter",system-ui,sans-serif; --disp:"Space Grotesk",system-ui,sans-serif;
    --mono:"IBM Plex Mono",ui-monospace,monospace; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--ink); font-family:var(--sans); }}
  header {{ padding:22px 24px 14px; border-bottom:1px solid var(--line); display:flex; align-items:baseline; gap:14px; }}
  h1 {{ font-family:var(--disp); font-size:20px; margin:0; }}
  .gen {{ color:var(--muted); font-size:12px; font-family:var(--mono); }}
  main {{ padding:18px 24px 60px; display:grid; gap:20px; max-width:1100px; }}
  h2 {{ font-size:13px; text-transform:uppercase; letter-spacing:.06em; color:var(--muted); margin:0 0 10px; }}
  .scores {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(190px,1fr)); gap:12px; }}
  .score {{ background:var(--panel); border:1px solid var(--line); border-left:3px solid var(--muted); border-radius:12px; padding:12px 14px; }}
  .score.good {{ border-left-color:var(--good); }} .score.accent {{ border-left-color:var(--accent); }}
  .score.warn {{ border-left-color:var(--warn); }} .score.bad {{ border-left-color:var(--bad); }}
  .s-top {{ display:flex; align-items:center; gap:8px; }}
  .metric {{ font-size:13px; font-weight:600; }} .plat {{ font-family:var(--mono); font-size:10px; color:var(--muted); text-transform:uppercase; }}
  .guard {{ margin-left:auto; font-size:9px; background:var(--warn-bg); color:var(--warn); padding:1px 6px; border-radius:5px; text-transform:uppercase; }}
  .s-val {{ font-family:var(--disp); font-size:22px; margin:8px 0 6px; }} .s-val .t {{ color:var(--muted); font-size:13px; }}
  .bar {{ height:5px; background:rgba(255,255,255,.08); border-radius:3px; overflow:hidden; }}
  .bar i {{ display:block; height:100%; background:var(--accent); }}
  .score.good .bar i {{ background:var(--good); }} .score.warn .bar i {{ background:var(--warn); }} .score.bad .bar i {{ background:var(--bad); }}
  .s-status {{ margin-top:7px; font-size:11px; text-transform:capitalize; color:var(--muted); }}
  .s-status.good {{ color:var(--good); }} .s-status.warn {{ color:var(--warn); }} .s-status.bad {{ color:var(--bad); }} .s-status.accent {{ color:var(--accent); }}
  .cols {{ display:grid; grid-template-columns:1.2fr 1fr; gap:20px; }}
  .panel {{ background:var(--panel); border:1px solid var(--line); border-radius:12px; padding:14px 16px; }}
  .hero {{ background:var(--bad-bg); color:var(--bad); border-radius:9px; padding:9px 12px; font-size:13px; font-weight:600; margin-bottom:10px; }}
  .hero.ok {{ background:var(--good-bg); color:var(--good); }}
  ul {{ list-style:none; margin:0; padding:0; display:grid; gap:7px; }}
  li {{ font-size:12.5px; display:flex; gap:9px; align-items:center; color:var(--muted); }}
  li b {{ color:var(--ink); }} .badge {{ font-family:var(--mono); font-size:10px; text-transform:uppercase; background:var(--accent-bg); color:var(--accent); padding:1px 6px; border-radius:5px; }}
  .att.over .wait {{ color:var(--bad); font-weight:600; }} .att .k {{ color:var(--ink); }}
  .ev {{ font-family:var(--mono); font-size:11px; color:var(--accent); }} .at {{ margin-left:auto; font-family:var(--mono); font-size:10.5px; }}
  .hitl {{ display:flex; gap:10px; flex-wrap:wrap; }}
  .chip {{ background:var(--panel); border:1px solid var(--line); border-radius:9px; padding:9px 13px; }}
  .chip .n {{ font-family:var(--disp); font-size:19px; }} .chip .l {{ font-size:10.5px; color:var(--muted); text-transform:uppercase; letter-spacing:.05em; }}
  .empty {{ color:var(--muted); font-style:italic; }}
</style></head>
<body>
  <header><h1>{brand} — ops console</h1><span class="gen">generated {generated}</span></header>
  <main>
    <section><h2>Scoreboard · actual vs target</h2><div class="scores">{scores}</div></section>
    <section class="cols">
      <div class="panel"><h2>Attention · awaiting review</h2>{hero}<ul>{attention}</ul></div>
      <div class="panel"><h2>HITL health · last 7 days</h2>
        <div class="hitl">
          <div class="chip"><div class="n">{avg_appr}</div><div class="l">avg approval (s)</div></div>
          <div class="chip"><div class="n">{kill}</div><div class="l">kill rate</div></div>
          <div class="chip"><div class="n">{edit}</div><div class="l">edit rate</div></div>
          <div class="chip"><div class="n">{reviewed}</div><div class="l">reviewed</div></div>
        </div>
        <h2 style="margin-top:16px">Impact · top posts</h2><ul>{impact}</ul>
      </div>
    </section>
    <section class="panel"><h2>Activity · content events</h2><ul>{activity}</ul></section>
  </main>
</body></html>"""
