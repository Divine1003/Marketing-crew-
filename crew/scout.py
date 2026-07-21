"""crew/scout.py — Scout (Stream D). Follows prompts/scout.md.

Watches the hour: collect, gate, sort, label, score, bandwagon, surface. The GATE is deterministic
code, not an LLM's mood (the kill decision must not depend on a model). It layers the new three-state
gate (block / flag / pass) on top of the existing scanner no-go screen.

Reconciliation worth stating: under the new plan most old no-go "kills" become FLAGS (surfaced with
the risk written on them). Only advice about one person's care is a hard BLOCK. Confidential material
and identifiable-patient data are the other blocks. Brand-named medicines, drug/treatment commentary,
NAFDAC/PCN-adjacent advertising, politics, tragedy, a named competitor or customer, and lurid material
all FLAG.

Scout never writes canon and never writes anything postable. It records scan_item rows and surfaces
content_item candidates; research leads are parked (logged, never surfaced to a person).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta

# no-go rule id -> (new state, risk note, regulatory). Only care-advice blocks; the rest flag.
_NOGO_MAP = {
    "no_go.solicitable_medical_advice":        ("block", "block.care_advice", False),
    "no_go.drug_treatment_and_outcome_claims": ("flag", "drug/treatment/outcome claim or commentary", True),
    "no_go.nafdac_pcn_advertising_rules":      ("flag", "reads as regulated advertising (NAFDAC/PCN)", True),
    "no_go.politics_and_elections":            ("flag", "political subject matter", False),
    "no_go.competitor_disputes":               ("flag", "named competitor", False),
    "no_go.live_tragedies_and_controversies":  ("flag", "death, tragedy, outbreak or live controversy", False),
}

# "worth acting on until", by kind. A lookup, not a guess (prompt §4).
WORTH_UNTIL_HOURS = {"breaking_news": 4, "trending_hashtag": 24, "policy_publication": 24 * 7, "evergreen": None}

# a medicine by brand FLAGS; its active ingredient is chemistry and passes (prompt §2 / decisions §2.3).
BRAND_MEDICINES = {"ozempic", "wegovy", "panadol", "augmentin", "ventolin", "lipitor", "tylenol",
                   "advil", "amoxil", "zyrtec", "viagra"}

_CONFIDENTIAL = ["fundraise", "raising a round", "series a", "series b", "seed round", "term sheet",
                 "unannounced", "not yet announced", "counterparty", "unpublished pricing", "headcount",
                 "tender", "internal target"]
_PATIENT_DATA = [r"\bMRN\b", r"hospital number", r"patient\s+[A-Z][a-z]+\b"]
_LURID = ["gruesome", "graphic photo", "shocking footage", "gone horribly wrong", "gore"]

PILLARS = {"category_education", "point_of_view", "proof", "product", "company"}


@dataclass
class ScoutItem:
    text: str
    source_url: str = ""
    bucket: str = "trends"                 # mentions | brand_competitor | trends | news | events | research
    kind_hint: str = "trending_hashtag"    # for worth-until
    audience: str = "trade"                # trade | public
    pillar: str = "point_of_view"
    why_now: str = ""
    bandwagon_answer: str = ""             # what we know that the timeline does not
    author_followers: int = 0


@dataclass
class GateResult:
    state: str                             # pass | flag | block
    reason: str = ""                       # rule id (block) or risk note (flag)
    regulatory: bool = False


@dataclass
class ScoutResult:
    surfaced: bool
    gate_state: str
    reason: str
    regulatory: bool
    sort: str                              # trend | reply | event | research_lead | nothing
    worth_until: datetime | None = None
    drop_reason: str | None = None         # hard_block | research_lead | below_bar | duplicate
    scan_item_id: str | None = None
    content_item_id: str | None = None


def scout_gate(text: str, *, screen, competitors=(), customers=()) -> GateResult:
    """Three-state gate. Block is short and absolute; between states, choose the safer (flag)."""
    low = text.lower()
    hit = screen.check(text)

    # ── BLOCK (absolute) ──
    if hit == "no_go.solicitable_medical_advice":
        return GateResult("block", "block.care_advice")
    if any(k in low for k in _CONFIDENTIAL):
        return GateResult("block", "block.confidential")
    if any(re.search(p, text) for p in _PATIENT_DATA):
        return GateResult("block", "block.patient_data")

    # ── FLAG (surfaced with the risk written on it) ──
    reasons: list[str] = []
    regulatory = False

    brands = [b for b in BRAND_MEDICINES if re.search(rf"\b{re.escape(b)}\b", low)]
    if brands:
        reasons.append(f"medicine named by brand ({brands[0]})"); regulatory = True

    if hit and hit in _NOGO_MAP:               # block already handled above
        _, note, reg = _NOGO_MAP[hit]
        reasons.append(note); regulatory = regulatory or reg

    named_comp = [c for c in competitors if c and c.lower() in low]
    if named_comp:
        reasons.append(f"named competitor ({named_comp[0]})")
    named_cust = [c for c in customers if c and c.lower() in low]
    if named_cust:
        reasons.append(f"named customer ({named_cust[0]})")
    if any(k in low for k in _LURID):
        reasons.append("lurid subject matter")

    if reasons:
        # dedupe while preserving order
        seen, uniq = set(), []
        for r in reasons:
            if r not in seen:
                seen.add(r); uniq.append(r)
        return GateResult("flag", "; ".join(uniq), regulatory)
    return GateResult("pass")


def _sort(item: ScoutItem) -> str:
    if item.bucket == "research":
        return "research_lead"                 # interesting but not urgent — waits for Researcher
    if item.bucket == "events":
        return "event"
    if item.bucket in ("mentions", "brand_competitor"):
        return "reply"
    return "trend"


def _has_bandwagon(answer: str) -> bool:
    a = (answer or "").strip().lower()
    return bool(a) and a not in ("nothing", "none", "n/a", "no")


def _worth_until(kind_hint: str, now: datetime) -> datetime | None:
    hours = WORTH_UNTIL_HOURS.get(kind_hint, 24)
    return None if hours is None else now + timedelta(hours=hours)


def run_item(item: ScoutItem, *, screen, now: datetime, competitors=(), customers=(),
             ledger=None) -> ScoutResult:
    """Gate -> sort -> bandwagon -> surface. Logs a scan_item; surfaces a content_item when it clears
    the bar. A block never surfaces (records its rule). A research lead never pings a person."""
    g = scout_gate(item.text, screen=screen, competitors=competitors, customers=customers)

    def _log(gate_state, drop_reason, no_go_hit=None):
        if ledger is None:
            return None
        return ledger.log_scan_item(source=item.bucket, source_url=item.source_url, raw=item.text,
                                    gate_state=gate_state, drop_reason=drop_reason, no_go_hit=no_go_hit)

    # BLOCK: never surfaced, at any score; record the rule.
    if g.state == "block":
        sid = _log("block", "hard_block", no_go_hit=g.reason)
        return ScoutResult(False, "block", g.reason, g.regulatory, "nothing",
                           drop_reason="hard_block", scan_item_id=sid)

    sort = _sort(item)

    # research lead: parked, never surfaced to a person.
    if sort == "research_lead":
        sid = _log("pass", "research_lead")
        return ScoutResult(False, g.state, g.reason, g.regulatory, "research_lead",
                           drop_reason="research_lead", scan_item_id=sid)

    # bandwagon: a point of view with no answer never surfaces.
    if item.pillar == "point_of_view" and not _has_bandwagon(item.bandwagon_answer):
        sid = _log(g.state, "below_bar")
        return ScoutResult(False, g.state, g.reason, g.regulatory, sort,
                           drop_reason="below_bar", scan_item_id=sid)

    # surface (flag or pass).
    sid = _log(g.state, None)
    wu = _worth_until(item.kind_hint, now)
    cid = None
    if ledger is not None:
        cid = ledger.create_content_item(kind="reply" if sort == "reply" else "trend_post",
                                         audience=item.audience, pillar=item.pillar,
                                         gate_state=g.state, why_now=item.why_now,
                                         expires_at=wu, risk_note=g.reason or None,
                                         second_approver_required=g.regulatory,
                                         origin_scan_id=sid)
    return ScoutResult(True, g.state, g.reason, g.regulatory, sort, worth_until=wu,
                       scan_item_id=sid, content_item_id=cid)
