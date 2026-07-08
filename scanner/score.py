"""scanner/score.py — deterministic rubric scoring.

Loads scanner/rubrics/<type>.yaml and turns a RawItem into (relevance, risk,
half_life, surface?). Deterministic so it's cheap, testable, and reproducible;
the scan-role agent (Stream B) can later refine the soft sub-scores, but the
surface gate and the misinformation rule stay rule-based.
"""
from __future__ import annotations

import math
import re
from datetime import datetime, timezone
from pathlib import Path

import yaml

from models import Classified, RawItem, ScoreResult

HERE = Path(__file__).resolve().parent
RUBRICS = HERE / "rubrics"
_BASE_RISK = {"trend": 0.15, "reply_candidate": 0.25, "event": 0.10}
_SATURATE = 3.0   # this many distinct keyword cues = full sub-score


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _frac(text: str, keywords: list[str]) -> float:
    low = text.lower()
    hits = sum(1 for k in keywords if k.lower() in low)
    return min(hits / _SATURATE, 1.0)


def _parse_dt(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _author_influence(followers: int | None) -> float:
    if not followers or followers <= 0:
        return 0.3
    return max(0.0, min(math.log10(followers + 1) / 5.0, 1.0))   # ~1e5 followers -> 1.0


class Scorer:
    def __init__(self, rubrics: dict[str, dict]):
        self.rubrics = rubrics

    @classmethod
    def load(cls, rubrics_dir: Path | None = None) -> "Scorer":
        rubrics_dir = rubrics_dir or RUBRICS
        rubrics = {}
        for p in rubrics_dir.glob("*.yaml"):
            doc = yaml.safe_load(p.read_text())
            rubrics[doc["type"]] = doc
        return cls(rubrics)

    def score(self, item: RawItem, cls: Classified) -> ScoreResult:
        rtype = cls.source_kind
        rb = self.rubrics[rtype]
        w = rb["weights"]
        sig = rb.get("signals", {})
        sub: dict[str, float] = {}

        sensitive_frac = _frac(item.text, sig.get("sensitive", []))
        safety = 1.0 - sensitive_frac

        if rtype == "trend":
            sub["brand_relevance"] = _frac(item.text, sig.get("brand_relevance", []))
            sub["freshness"] = self._freshness(item, rb["half_life_hours"])
            sub["safety"] = safety
            half_life = rb["half_life_hours"]

        elif rtype == "reply_candidate":
            sub["brand_relevance"] = _frac(item.text, sig.get("brand_relevance", []))
            sub["author_influence"] = _author_influence(item.author_followers)
            opp_map = rb.get("opportunity_types", {})
            sub["opportunity"] = opp_map.get(cls.opportunity_type or "other", 0.2)
            sub["sentiment_fit"] = safety            # hostile cues lower fit
            half_life = rb["half_life_hours"]

        elif rtype == "event":
            sub["topic_fit"] = _frac(item.text, sig.get("topic_fit", []))
            sub["nigeria_relevance"] = _frac(item.text, sig.get("nigeria_relevance", []))
            prox, eff_half = self._deadline(item, rb["half_life_hours"])
            sub["deadline_proximity"] = prox
            sub["cost_effort"] = self._cost_effort(item)
            half_life = eff_half
        else:
            raise ValueError(f"no rubric for type {rtype!r}")

        relevance = round(sum(w[k] * sub[k] for k in w), 4)
        risk = round(min(_BASE_RISK.get(rtype, 0.3) + 0.5 * sensitive_frac, 1.0), 4)

        # Hard rule: misinformation is never auto-surfaced (flag-only to a human).
        if rtype == "reply_candidate" and cls.opportunity_type == "misinformation":
            return ScoreResult(relevance, risk, half_life, False,
                               "misinformation: flag-only, never auto-drafted", sub)

        surface = relevance >= rb["threshold"] and risk <= rb["risk_cap"]
        reason = (f"relevance {relevance:.2f} {'>=' if surface else '<'} {rb['threshold']}, "
                  f"risk {risk:.2f} {'<=' if risk <= rb['risk_cap'] else '>'} {rb['risk_cap']}")
        return ScoreResult(relevance, risk, half_life, surface, reason, sub)

    # ── sub-score helpers ────────────────────────────────────────────────────
    def _freshness(self, item: RawItem, half_life: float) -> float:
        dt = _parse_dt(item.published_at)
        if not dt:
            return 0.7
        age_h = (_now() - dt).total_seconds() / 3600.0
        return max(0.0, 1.0 - age_h / max(half_life, 1.0))

    def _deadline(self, item: RawItem, default_half: float) -> tuple[float, float]:
        ev = item.event or {}
        deadlines = [_parse_dt(ev.get("cfp_deadline")), _parse_dt(ev.get("reg_deadline")),
                     _parse_dt(ev.get("event_date"))]
        deadlines = [d for d in deadlines if d]
        if not deadlines:
            return 0.4, default_half
        nearest = min(deadlines)
        hours = (nearest - _now()).total_seconds() / 3600.0
        if hours <= 0:
            return 0.0, 1.0                      # passed -> not urgent / stale
        prox = max(0.0, min(1.0 - (hours / 24.0) / 30.0, 1.0))   # within 30 days ramps up
        return prox, min(default_half, hours)

    def _cost_effort(self, item: RawItem) -> float:
        cost = (item.event or {}).get("est_cost_ngn")
        if cost is None:
            return 0.6
        return max(0.0, min(1.0 - float(cost) / 1_000_000.0, 1.0))   # cheaper -> higher
