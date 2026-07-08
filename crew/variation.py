"""crew/variation.py — reply variation guard.

The reply lane must not fire near-identical replies repeatedly (looks like a bot,
annoys people). This is a deterministic Jaccard check over normalized token sets
so it's cheap and testable; a learned-embedding version can swap in later behind
the same `too_similar` signature.
"""
from __future__ import annotations

import re

_WORD = re.compile(r"[a-z0-9']+")


def _tokens(text: str) -> set[str]:
    return set(_WORD.findall((text or "").lower()))


def jaccard(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    inter = len(ta & tb)
    union = len(ta | tb)
    return inter / union if union else 0.0


def too_similar(candidate: str, recent: list[str], threshold: float = 0.6) -> bool:
    """True if the candidate is >= threshold Jaccard-similar to any recent reply."""
    return any(jaccard(candidate, r) >= threshold for r in recent)
