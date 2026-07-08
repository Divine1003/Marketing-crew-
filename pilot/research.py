"""pilot/research.py — the monthly market-research brief.

Agent-synthesized brief for the coming month: competitor watch, sector signals,
opportunities, risks, and recommended focus themes that seed the calendar. In the
pilot the model works from the brand/competitor context (and any scanned headlines
passed in); once Stream C is live, real scanned items feed the same generator.

The system prompt enforces the locked boundary: NO clinical/health advice.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from agent_io import complete_json
import prompt_loader
import brand as brandcfg

# Prompts live in prompts/research.system.md and prompts/research.user.md (edit there).
# List-typed sections parsed straight from the model JSON:
_KEYS = ("competitor_watch", "sector_signals", "opportunities", "risks", "recommended_focus",
         "trends", "fintech_health_finance", "social_media_intelligence", "global_healthtech_trends")


@dataclass
class Research:
    month: str
    competitor_watch: list[str]
    sector_signals: list[str]
    opportunities: list[str]
    risks: list[str]
    recommended_focus: list[str]
    trends: list[str] = field(default_factory=list)
    fintech_health_finance: list[str] = field(default_factory=list)
    social_media_intelligence: list[str] = field(default_factory=list)
    global_healthtech_trends: list[str] = field(default_factory=list)
    stats: list[dict] = field(default_factory=list)
    events: list[dict] = field(default_factory=list)
    summary: str = ""


def generate_research(client, *, brand: str, competitors: list[str], month_label: str,
                      scanned_headlines: list[str] | None = None) -> Research:
    scanned_block = ""
    if scanned_headlines:
        joined = "\n".join(f"- {h}" for h in scanned_headlines[:20])
        scanned_block = f"Recently scanned headlines to consider:\n{joined}\n"
    data = complete_json(
        client, role="scan",
        system=prompt_loader.render("research.system.md", brand=brand,
                                    products=brandcfg.products_line(),
                                    competitors=brandcfg.competitors_block()),
        user=prompt_loader.render("research.user.md", month=month_label, brand=brand,
                                  products=brandcfg.products_line(), home_market=brandcfg.HOME_MARKET,
                                  competitors=brandcfg.competitors_block(), scanned_block=scanned_block),
    )
    return Research(
        month=month_label,
        **{k: list(data.get(k, [])) for k in _KEYS},
        stats=[s for s in data.get("stats", []) if isinstance(s, dict)][:4],
        events=[e for e in data.get("events", []) if isinstance(e, dict)][:4],
        summary=str(data.get("executive_summary", "")).strip(),
    )


def render_telegram(r: Research, *, brand: str) -> list[str]:
    """Native Telegram messages (parse_mode=HTML): bold headings, bullet lines, no
    markdown symbols. Split into <=4096-char messages. Sections renamed per spec."""
    import html as _h

    sections = [
        ("Competitive Landscape", r.competitor_watch),
        ("Key Trends", r.sector_signals),
        ("Opportunities", r.opportunities),
        ("Risks", r.risks),
        ("Recommended Focus Themes", r.recommended_focus),
    ]
    header = f"<b>{_h.escape(brand)} — Market Research · {_h.escape(r.month)}</b>"
    blocks = []
    for title, items in sections:
        lines = [f"<b>{_h.escape(title)}</b>"]
        lines += [f"• {_h.escape(i)}" for i in (items or ["(none)"])]
        blocks.append("\n".join(lines))

    messages, cur = [], header
    for b in blocks:
        candidate = f"{cur}\n\n{b}"
        if len(candidate) > 3800:            # headroom under Telegram's 4096 limit
            messages.append(cur)
            cur = b
        else:
            cur = candidate
    if cur:
        messages.append(cur)
    return messages
