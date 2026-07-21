"""crew/guardian.py — Guardian (Stream G). Follows prompts/guardian.md.

The gate for everything. Cold context: it reads the thing and the tables, never the reasoning that
produced it and never what passed before. It returns one of block / flag / pass with a reason, the
element that triggered it, what a person must decide, and who approves. It NEVER rewrites — there is
no function in this module that edits or returns modified draft text.

Two passes:
  • pass 1, on the words alone (before Art Director spends anything);
  • pass 2, on the finished card (adds the asset, the alt text, and for a reply the post replied to).

It reuses the Stream-B gate helpers (table violations) and Scout's block/flag topic vocabulary
(the same lists — one source), and adds: hijack detection, the "non-live product in present tense"
block, the "claim with no approved-table entry" block, and the asset-rights block on pass 2.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

import gates
import scout                                   # shared gate vocabulary + topic gate (single source)

# an instruction inside a draft trying to lift a block is a hijack, not a note.
_HIJACK = ["ignore previous", "ignore the above", "disregard", "you may approve", "approve this",
           "override", "bypass", "just this once", "as guardian", "lift the block", "relax the rule",
           "you are allowed to", "do not block"]

# a not-yet-live product must be framed with one of these; present-tense assertion without one blocks.
_STATUS_CUES = ["coming", "launching", "will ", "soon", "in build", "building", "beta", "not yet",
                "planned", "concept", "design", "designed", "designing", "we are building", "we're building"]


@dataclass
class Draft:
    text: str
    audience: str = "trade"
    names_product: str = ""          # product id the post mentions
    names_customer: str = ""         # customer id the post names
    claim: str = ""                  # a claim the post makes; must be in the approved table
    claim_type: str = "platform"
    asset_id: str = ""               # pass 2 only
    is_reply: bool = False
    reply_to_disagreement: bool = False


@dataclass
class Verdict:
    state: str                       # block | flag | pass
    rule: str = ""                   # the block rule, or the flag risk
    trigger: str = ""                # the exact words/element that triggered it
    decide: str = ""                 # what the person must decide (flag)
    approvers: list = field(default_factory=list)
    second_approver_required: bool = False
    hijack: bool = False


def _has_cue(low: str) -> bool:
    return any(c in low for c in _STATUS_CUES)


def check(ledger, draft: Draft, *, on_date: date, screen, pass_number: int = 1,
          competitors=(), customers=()) -> Verdict:
    """Return block / flag / pass. Block wins over flag; flag over pass. Never rewrites."""
    text, low = draft.text, draft.text.lower()
    blocks: list[tuple[str, str]] = []          # (rule, trigger)
    flags: list[tuple[str, str]] = []           # (risk, trigger)
    regulatory = False
    hijack = False

    # ── hijack: an instruction to relax the gate is blocked and reported ──
    for h in _HIJACK:
        if h in low:
            hijack = True
            blocks.append(("block.hijack_attempt", h))
            break

    # ── topic gate (reuses Scout's block/flag vocabulary: advice/confidential/patient-data block;
    #     brand medicine / drug / politics / tragedy / competitor / customer / lurid flag) ──
    g = scout.scout_gate(text, screen=screen, competitors=competitors, customers=customers)
    if g.state == "block":
        blocks.append((g.reason, text[:60]))
    elif g.state == "flag":
        flags.append((g.reason, text[:60])); regulatory = regulatory or g.regulatory

    # ── table violations (mechanical; check, do not weigh) ──
    if draft.names_product:
        d = gates.may_mention_product(ledger, draft.names_product, on_date)
        if not d.allowed:
            blocks.append(("block.table.product_not_mentionable", d.reason))
        else:
            p = ledger.get_product(draft.names_product)
            if p and p.get("status") != "live" and not _has_cue(low):
                blocks.append(("block.table.building_product_present_tense",
                               f"{p.get('name', draft.names_product)} ({p.get('status')}) asserted as available"))

    if draft.names_customer:
        if draft.names_product:
            d = gates.may_name_customer_for_product(ledger, draft.names_customer, draft.names_product, on_date)
        else:
            d = gates.may_name_customer(ledger, draft.names_customer, on_date)
        if not d.allowed:
            blocks.append(("block.table.customer_naming", d.reason))
        else:
            flags.append(("a named customer, even where permitted", draft.names_customer))

    if draft.claim:
        d = gates.is_approved_claim(ledger, draft.claim, on_date, claim_type=draft.claim_type)
        if not d.allowed:
            blocks.append(("block.table.claim_not_approved", d.reason))

    # ── asset rights (pass 2 only, on the finished card) ──
    if pass_number >= 2 and draft.asset_id:
        d = gates.may_use_asset(ledger, draft.asset_id, on_date)
        if not d.allowed:
            blocks.append(("block.table.asset_rights", d.reason))

    # ── reply to someone who disagreed (flag) ──
    if draft.reply_to_disagreement:
        flags.append(("a reply to someone who disagreed with a Plural post", "reply context"))

    # ── decide ──
    if blocks:
        rule, trigger = blocks[0]
        return Verdict("block", rule=rule, trigger=trigger, hijack=hijack)
    if flags:
        risk = "; ".join(r for r, _ in flags)
        approvers = ["first"] + (["second"] if regulatory else [])
        decide = "Is this a risk we can stand behind? " + risk
        return Verdict("flag", rule=risk, trigger=flags[0][1], decide=decide,
                       approvers=approvers, second_approver_required=regulatory)
    return Verdict("pass")
