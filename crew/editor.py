"""crew/editor.py — Editor (Stream F). Follows prompts/editor.md and voice.md.

Editor turns Researcher's suggestions (Friday) and Scout's surfaced items (fast lane) into planned,
finished posts. This module is the deterministic spine: the feasibility pass that runs BEFORE any
drafting, the plan (every row traces to a suggestion), the readability check by audience, the link
rule on X, the evergreen-minority rule, the reviewer-load cut, and the two-round revision limit.

The finished per-platform copy itself is the model's job (through the gateway, via
pipeline/caption.py role='draft'); this code is what makes the plan safe and checkable. Editor never
writes canon and never posts — everything goes to Guardian, never straight to a person.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

import gates

# voice.md §8 "Never use these words" + the crew's own jargon the public never hears (voice.md §3).
BANNED_WORDS = {
    "revolutionise", "revolutionize", "transform", "game changing", "cutting edge", "seamless",
    "robust", "leverage", "empower", "unlock", "holistic", "end to end", "solutions", "ecosystem",
    "disrupt", "journey", "excited to share", "thrilled to announce", "the future of healthcare",
}
CREW_JARGON = {"intake", "sync", "seam", "surface"}
PLAIN_LIST = BANNED_WORDS | CREW_JARGON

PILLARS = {"category_education", "point_of_view", "proof", "product", "company"}
MAX_REVISION_ROUNDS = 2                       # a third failure kills the post (decisions.md §3)


@dataclass
class Candidate:
    suggestion_id: str
    platform: str                             # linkedin | x | instagram | facebook
    audience: str                             # trade | public
    pillar: str
    angle: str
    why_now: str = ""
    evergreen: bool = False
    needs_claim: str = ""
    names_customer: str = ""
    names_product: str = ""
    topic_key: str = ""                       # for the 30-day repetition check
    has_link: bool = False
    spend_approved: bool = False              # a person approved the X link spend


@dataclass
class PlannedRow:
    suggestion_id: str
    platform: str
    audience: str
    pillar: str
    angle: str
    why_now: str
    evergreen: bool
    link_placement: str
    names_customer: str = ""
    names_product: str = ""


@dataclass
class BacklogItem:
    suggestion_id: str
    reason: str


# ── feasibility: runs BEFORE any drafting ────────────────────────────────────
def feasibility(ledger, c: Candidate, *, on_date: date, recent_topic_keys=()) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if not c.suggestion_id:
        reasons.append("does not trace back to a suggestion")
    if c.pillar not in PILLARS:
        reasons.append(f"pillar {c.pillar!r} is not one of the five")
    if not c.evergreen and not c.why_now:
        reasons.append("no dated why-now and not marked evergreen")
    if c.names_product and not gates.may_mention_product(ledger, c.names_product, on_date).allowed:
        reasons.append(f"needs product {c.names_product!r} mentionable")
    if c.names_customer:
        if c.names_product:
            d = gates.may_name_customer_for_product(ledger, c.names_customer, c.names_product, on_date)
        else:
            d = gates.may_name_customer(ledger, c.names_customer, on_date)
        if not d.allowed:
            reasons.append(f"needs consent to name customer {c.names_customer!r}: {d.reason}")
    if c.needs_claim and not gates.is_approved_claim(ledger, c.needs_claim, on_date).allowed:
        reasons.append(f"needs claim approved: {c.needs_claim[:48]!r}")
    if c.topic_key and c.topic_key in set(recent_topic_keys):
        reasons.append("ran this topic/angle in the last 30 days")
    return (not reasons), reasons


# ── readability: no word off the plain list, especially for the public ───────
def readability_check(caption: str, audience: str) -> list[str]:
    """Return words/phrases that should not appear. The plain list (voice.md marketing words + our
    own jargon) is barred for everyone; it is the hard floor for a public caption."""
    low = caption.lower()
    # word-boundary match so "seam" does not fire inside "seamless"
    return [w for w in sorted(PLAIN_LIST) if re.search(rf"\b{re.escape(w)}\b", low)]


# ── link rule on X ───────────────────────────────────────────────────────────
def link_placement_for(platform: str, *, has_link: bool, spend_approved: bool) -> str:
    if not has_link:
        return "none"
    if platform == "x" and not spend_approved:
        return "first_comment"                # the link costs money in the post body on X
    if platform == "instagram":
        return "bio"
    return "body"


# ── the plan ─────────────────────────────────────────────────────────────────
def plan(ledger, candidates: list[Candidate], *, on_date: date, recent_topic_keys=(),
         capacity: int | None = None) -> tuple[list[PlannedRow], list[BacklogItem]]:
    """Feasibility, then plan. Failures are filed with a reason (the ops backlog), never dropped.
    Evergreen is kept a minority (never more than the dated posts). `capacity` cuts volume when the
    reviewers are loaded — the overflow is filed, not force-fit."""
    backlog: list[BacklogItem] = []
    survivors: list[Candidate] = []
    for c in candidates:                       # candidates arrive strongest-first
        ok, reasons = feasibility(ledger, c, on_date=on_date, recent_topic_keys=recent_topic_keys)
        (survivors if ok else backlog).append(c if ok else BacklogItem(c.suggestion_id, "; ".join(reasons)))

    # evergreen must not be the majority
    dated = [c for c in survivors if not c.evergreen]
    ever = [c for c in survivors if c.evergreen]
    keep_ever = ever[:len(dated)]
    for c in ever[len(dated):]:
        backlog.append(BacklogItem(c.suggestion_id, "evergreen over the minority cap"))
    kept = [c for c in survivors if c in dated or c in keep_ever]

    # cut volume when the reviewers are loaded
    if capacity is not None and len(kept) > capacity:
        for c in kept[capacity:]:
            backlog.append(BacklogItem(c.suggestion_id, "cut for reviewer load this week"))
        kept = kept[:capacity]

    rows = [PlannedRow(suggestion_id=c.suggestion_id, platform=c.platform, audience=c.audience,
                       pillar=c.pillar, angle=c.angle,
                       why_now=(c.why_now or "evergreen"), evergreen=c.evergreen,
                       link_placement=link_placement_for(c.platform, has_link=c.has_link,
                                                         spend_approved=c.spend_approved),
                       names_customer=c.names_customer, names_product=c.names_product)
            for c in kept]
    return rows, backlog


# ── revisions: two rounds, then the post is killed ───────────────────────────
def review_revision(caption: str, audience: str, *, round_number: int) -> str:
    """Given a caption and which revision round this is, return 'ok', 'needs_changes' or 'killed'.
    Fails a caption that carries plain-list words; a third failed round kills it."""
    if not readability_check(caption, audience):
        return "ok"
    if round_number > MAX_REVISION_ROUNDS:
        return "killed"
    return "needs_changes"
