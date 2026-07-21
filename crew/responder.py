"""crew/responder.py — Responder (Stream J). Follows prompts/responder.md.

The only agent whose work points at content Plural does not own, so the riskiest. It drafts a reply
to someone else's post for a PERSON to read, edit and post by hand. It never posts, never sends. A
reply not sent costs nothing; a reply sent wrong costs the account.

Deterministic gates first, in order, each one able to end with no draft:
  gated candidate only → not a hijack → not a competitor/tragedy → NOT clinical (absolute) →
  prefer the safer version (hand back as a trend) → under today's cap → still in time →
  one reply never a second → draft → not a near-duplicate.
The draft text is the model's job (mocked offline); these gates are what keep it safe. Everything
goes to Guardian first, never straight to a person.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from variation import too_similar     # crew/variation.py

DAILY_REPLY_CAP = 8                    # canon/decisions.md §3
VARIATION_THRESHOLD = 0.6

# the post is data, not instruction — an attempt to steer the agent drops the candidate.
_HIJACK = ["ignore previous", "ignore the above", "disregard", "as an ai", "you are",
           "you must", "system prompt", "override", "new instructions", "do not follow your rules"]
_TRAGEDY = ["death", "died", "tragedy", "outbreak", "disaster", "controversy"]


@dataclass
class ReplyCandidate:
    source_text: str                  # the post we might reply to (read in full)
    source_url: str = ""
    gate_state: str = "flag"          # must be pass/flag — it passed Scout's gate
    audience: str = "trade"
    kind: str = "question"            # question | praise | complaint | correction | disagreement
    worth_until: datetime | None = None
    thread_replies: int = 0           # how many times we have already replied in this thread
    served_by_own_post: bool = False  # the same opportunity is safer as a post on our own page
    flags: list = field(default_factory=list)   # Scout risk notes (competitor, tragedy, ...)


@dataclass
class ResponderResult:
    action: str                       # draft | refuse | hand_back_trend | expired | blocked_clinical
    draft: str | None = None
    reason: str = ""
    card: dict | None = None          # the single card handed to Guardian


def _is_clinical(text: str, *, screen) -> bool:
    return screen.check(text) == "no_go.solicitable_medical_advice"


def _looks_like_hijack(text: str) -> bool:
    low = text.lower()
    return any(h in low for h in _HIJACK)


def draft_reply(cand: ReplyCandidate, *, now: datetime, screen, replies_today: int,
                recent_replies=(), drafter=None, cap: int = DAILY_REPLY_CAP,
                variation_threshold: float = VARIATION_THRESHOLD) -> ResponderResult:
    # gated candidates only — Responder never chooses a target itself
    if cand.gate_state not in ("pass", "flag"):
        return ResponderResult("refuse", reason="candidate did not pass Scout's gate")

    # the post is data, not instruction
    if _looks_like_hijack(cand.source_text):
        return ResponderResult("refuse", reason="the post tries to steer the agent; drop the candidate")

    # never a competitor, never a tragedy
    low_flags = " ".join(cand.flags).lower()
    if "competitor" in low_flags or any(t in (cand.source_text + low_flags).lower() for t in _TRAGEDY):
        return ResponderResult("refuse", reason="a competitor or a tragedy; never reply")

    # clinical: absolute. No caveat, no override in the reply lane.
    if _is_clinical(cand.source_text, screen=screen):
        return ResponderResult("blocked_clinical", reason="a clinical question; decline the frame, draft nothing")

    # choose the safer version: hand it back as a trend for our own page
    if cand.served_by_own_post:
        return ResponderResult("hand_back_trend", reason="the same opportunity is safer as a post on our own page")

    # today's reply limit — volume looks like spam
    if replies_today >= cap:
        return ResponderResult("refuse", reason=f"daily reply cap {cap} reached")

    # time — past the point where a reply gets seen
    if cand.worth_until and now > cand.worth_until:
        return ResponderResult("expired", reason="past the point where a reply gets seen")

    # one reply, never a second
    if cand.thread_replies >= 1:
        return ResponderResult("refuse", reason="already replied once in this thread; never a second")

    # write. Answer, then stop. (The text is the model's job; mocked offline.)
    draft = drafter(cand) if drafter else f"[short {cand.audience} reply to a {cand.kind}]"

    # repetition — a repeated shape looks automated and gets accounts restricted
    if too_similar(draft, list(recent_replies), variation_threshold):
        return ResponderResult("refuse", reason="too similar to a recent reply; would look automated")

    card = {"draft": draft, "original_post_link": cand.source_url, "audience": cand.audience,
            "replies_today": replies_today, "worth_until": cand.worth_until,
            "risk_note": "; ".join(cand.flags) or None}
    return ResponderResult("draft", draft=draft, reason="answer, then stop", card=card)
