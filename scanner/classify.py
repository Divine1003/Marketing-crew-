"""scanner/classify.py — what kind of candidate is this, and where does it go.

Deterministic, cue-based. The bucket's `surface_as` (sources.yaml) is the base
type; reply candidates are refined into an opportunity type (question / praise /
complaint / misinformation / other) because that drives both the rubric and the
hard rule that misinformation is never auto-drafted.
"""
from __future__ import annotations

import re

from models import Classified, RawItem

_QUESTION = re.compile(r"\?|\b(how|what|which|anyone|recommend|looking for|is there)\b", re.I)
_PRAISE = re.compile(r"\b(love|great|amazing|thank you|shoutout|impressed|best)\b", re.I)
_COMPLAINT = re.compile(r"\b(timeout|down|crash|slow|broken|terrible|useless|no support|keeps? failing|frustrat)\b", re.I)
_MISINFO = re.compile(r"\b(cure for|home remedy cures|vaccines cause|miracle|detox cures|drink .* to cure)\b", re.I)


def opportunity_type(text: str) -> str:
    if _MISINFO.search(text):
        return "misinformation"
    if _COMPLAINT.search(text):
        return "complaint"
    if _QUESTION.search(text):
        return "question"
    if _PRAISE.search(text):
        return "praise"
    return "other"


def classify(item: RawItem, primary_platform: str = "linkedin",
             surface_as: str | None = None) -> Classified:
    base = surface_as or {
        "brand_competitor": "reply_candidate",
        "health_news": "research",
        "trends": "trend",
        "events": "event",
    }.get(item.bucket, "research")

    if base == "research":
        return Classified(source_kind="research", content_kind=None, lane=None, platform=None)

    if base == "trend":
        # ride via our own post on the primary surface (or where it's trending)
        return Classified(source_kind="trend", content_kind="trend_post",
                          lane="fast_lane", platform=item.platform or primary_platform)

    if base == "event":
        return Classified(source_kind="event", content_kind="event", lane="digest", platform=None)

    # reply_candidate — reply happens ON the platform of the original post
    opp = opportunity_type(item.text)
    return Classified(source_kind="reply_candidate", content_kind="reply",
                      lane="fast_lane", platform=item.platform or primary_platform,
                      opportunity_type=opp)
