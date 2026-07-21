"""crew/researcher.py — Researcher (Stream E). Follows prompts/researcher.md.

Runs weekly, before Editor. The suggestions are the deliverable; everything above them justifies them.
This module is the deterministic spine: it validates every suggestion, turns a claim gap into a
PROPOSAL (never writes around it), refuses to suggest naming a customer the table forbids or mentioning
a product the table forbids, and names source disagreements without settling them.

The retrieval and the writing are the model's job (through the gateway, role='researcher'); this code
is what makes the output safe and checkable. Researcher never writes canon — it proposes; a human
approves.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import gates

PILLARS = {"category_education", "point_of_view", "proof", "product", "company"}
AUDIENCES = {"trade", "public"}


@dataclass
class Suggestion:
    what: str                    # what you found, cited
    why: str                     # why it matters to Plural specifically
    post: str                    # the post proposed (a description, never a finished caption)
    audience: str
    pillar: str
    source_url: str
    why_now: str = ""            # the dated thing it hangs on
    evergreen: bool = False      # or explicitly evergreen
    needs_claim: str = ""        # a claim the post depends on; must be approved
    names_customer: str = ""     # a customer id it would name
    names_product: str = ""      # a product id it would mention
    bandwagon_answer: str = ""   # for a point of view


def _has_bandwagon(answer: str) -> bool:
    a = (answer or "").strip().lower()
    return bool(a) and a not in ("nothing", "none", "n/a", "no")


def validate_suggestion(s: Suggestion) -> list[str]:
    """Every suggestion carries a source, a pillar and an audience (prompt §What you produce)."""
    problems = []
    if not s.source_url:
        problems.append("no source link")
    if s.pillar not in PILLARS:
        problems.append(f"pillar {s.pillar!r} is not one of the five")
    if s.audience not in AUDIENCES:
        problems.append(f"audience {s.audience!r} is not trade/public")
    if not s.evergreen and not s.why_now:
        problems.append("no dated 'why now' and not marked evergreen")
    if s.pillar == "point_of_view" and not _has_bandwagon(s.bandwagon_answer):
        problems.append("a point of view with no bandwagon answer")
    return problems


def process_suggestion(ledger, s: Suggestion, *, on_date: date, proposed_by: str = "researcher") -> dict:
    """Validate, check the tables, and either record the suggestion or raise a proposal for the gap."""
    problems = validate_suggestion(s)
    if problems:
        return _record(ledger, s, "rejected_invalid", note="; ".join(problems))

    # never suggest naming a customer the table forbids, or a product the table forbids
    if s.names_customer and not gates.may_name_customer(ledger, s.names_customer, on_date).allowed:
        return _record(ledger, s, "rejected_table", note=f"would name customer {s.names_customer!r} the table forbids")
    if s.names_product and not gates.may_mention_product(ledger, s.names_product, on_date).allowed:
        return _record(ledger, s, "rejected_table", note=f"would mention product {s.names_product!r} the table forbids")

    # a suggestion that needs an unapproved claim PROPOSES the claim — it does not write around it
    if s.needs_claim and not gates.is_approved_claim(ledger, s.needs_claim, on_date).allowed:
        pid = ledger.add_canon_proposal(target="approved_claim",
                                        diff=f"approve claim: {s.needs_claim}",
                                        proposed_by=proposed_by, rationale=s.why)
        return _record(ledger, s, "blocked_needs_claim", note=f"raised claim proposal {pid}", proposal_id=pid)

    return _record(ledger, s, "proposed")


def _record(ledger, s: Suggestion, status: str, *, note: str | None = None, proposal_id: str | None = None) -> dict:
    sid = ledger.add_suggestion(observation=s.what, so_what=s.why, pillar=s.pillar, audience=s.audience,
                                why_now=(s.why_now or "evergreen") if (s.why_now or s.evergreen) else None,
                                source_url=s.source_url, gap_note=note, status=status)
    return {"id": sid, "status": status, "note": note, "proposal_id": proposal_id}


# ── the brief: disagreements are NAMED, never settled ────────────────────────
@dataclass
class Disagreement:
    topic: str
    position_a: str
    source_a: str
    position_b: str
    source_b: str
    # deliberately no "resolution" field — Researcher does not settle it


@dataclass
class Finding:
    """A single brief item. researcher.md: "Every claim carries a source link." So the citation lives
    ON the item, not beside it — this is where a source URL has somewhere real to go."""
    text: str
    source: str = ""             # the source link (a URL) the claim carries
    date: str = ""               # the dated thing it hangs on, if any


@dataclass
class Brief:
    week_start: str
    # each list holds Finding(text, source, date) — every claim carries its own source link
    sector_movement: list = field(default_factory=list)
    competitor_watch: list = field(default_factory=list)
    lessons_other_markets: list = field(default_factory=list)
    tactics_worth_stealing: list = field(default_factory=list)
    what_people_ask: list = field(default_factory=list)
    disagreements: list[Disagreement] = field(default_factory=list)


def _findings(rows) -> list[Finding]:
    """Coerce model/JSON rows into Findings. Accepts {text,source,date} dicts or bare strings."""
    out: list[Finding] = []
    for r in rows or []:
        if isinstance(r, Finding):
            out.append(r)
        elif isinstance(r, dict):
            out.append(Finding(text=(r.get("text") or "").strip(),
                               source=(r.get("source") or r.get("url") or "").strip(),
                               date=(r.get("date") or "").strip()))
        elif isinstance(r, str):
            out.append(Finding(text=r.strip()))
    return out


def brief_from_dict(d: dict) -> Brief:
    """Build a Brief from a model's JSON output. Citations are preserved per item; disagreements are
    carried as named, never settled. This is the ONLY constructor used by the real research call."""
    dis = [Disagreement(topic=x.get("topic", ""), position_a=x.get("position_a", ""),
                        source_a=x.get("source_a", ""), position_b=x.get("position_b", ""),
                        source_b=x.get("source_b", ""))
           for x in (d.get("disagreements") or []) if isinstance(x, dict)]
    return Brief(week_start=(d.get("week_start") or "").strip(),
                 sector_movement=_findings(d.get("sector_movement")),
                 competitor_watch=_findings(d.get("competitor_watch")),
                 lessons_other_markets=_findings(d.get("lessons_other_markets")),
                 tactics_worth_stealing=_findings(d.get("tactics_worth_stealing")),
                 what_people_ask=_findings(d.get("what_people_ask")),
                 disagreements=dis)


def record_brief(ledger, brief: Brief) -> str:
    lines = [f"Sector movement: {len(brief.sector_movement)} items",
             f"Competitor watch: {len(brief.competitor_watch)} items",
             f"Lessons (other markets): {len(brief.lessons_other_markets)} items",
             f"Tactics worth stealing: {len(brief.tactics_worth_stealing)} items",
             f"What people ask: {len(brief.what_people_ask)} items"]
    for d in brief.disagreements:
        lines.append(f"DISAGREEMENT on {d.topic}: [{d.source_a}] {d.position_a}  VS  "
                     f"[{d.source_b}] {d.position_b}  (named, not settled)")
    return ledger.add_research_brief(week_start=brief.week_start, body="\n".join(lines))
