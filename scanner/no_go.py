"""scanner/no_go.py — the hard safety gate.

Deterministic, runs BEFORE classification/scoring/drafting. A hit returns the
canon rule id (no_go.<slug>); the caller records it in scan_item.no_go_hit and
never surfaces the item. Deterministic on purpose: for a regulated health brand
the kill decision must not depend on an LLM's mood. An optional LLM second-pass
can only ADD kills, never overturn a deterministic hit.

Tune toward over-killing: a false positive costs a missed draft; a false
negative lets the brand engage a danger topic.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent


def _flatten_competitors(comp) -> list[str]:
    """Accept either a flat list or a {product_line: [names]} mapping; return a deduped list."""
    if isinstance(comp, dict):
        seen, out = set(), []
        for group in comp.values():
            for name in group or []:
                if name and name not in seen:
                    seen.add(name); out.append(name)
        return out
    return list(comp or [])


def _load_competitors() -> list[str]:
    """Single source of truth: canon/brand.yaml (per product line). Falls back to
    scanner/sources.yaml only if the brand file is missing."""
    brand = HERE.parent / "canon" / "brand.yaml"
    try:
        if brand.exists():
            data = yaml.safe_load(brand.read_text()) or {}
            names = _flatten_competitors(data.get("competitors", []))
            if names:
                return names
    except Exception:
        pass
    src = HERE / "sources.yaml"
    if src.exists():
        return (yaml.safe_load(src.read_text()).get("settings", {}) or {}).get("competitors", []) or []
    return []
COMPETITOR_RULE = "no_go.competitor_disputes"


@dataclass
class NoGoRule:
    id: str
    description: str
    regexes: list[re.Pattern]


class NoGoScreen:
    def __init__(self, rules: list[NoGoRule], competitors: list[str]):
        self.rules = rules
        self.competitors = [c.lower() for c in competitors]

    @classmethod
    def load(cls, rules_path: Path | None = None, competitors: list[str] | None = None) -> "NoGoScreen":
        rules_path = rules_path or (HERE / "no_go_rules.yaml")
        doc = yaml.safe_load(rules_path.read_text())
        rules = [
            NoGoRule(
                id=r["id"],
                description=r.get("description", ""),
                regexes=[re.compile(p, re.IGNORECASE) for p in r.get("patterns", [])],
            )
            for r in doc.get("rules", [])
        ]
        if competitors is None:
            competitors = _load_competitors()
        return cls(rules, competitors or [])

    def check(self, text: str) -> str | None:
        """Return the first matching canon rule id, or None if clean."""
        if not text:
            return None
        low = text.lower()
        for rule in self.rules:
            if rule.id == COMPETITOR_RULE:
                # Fire only when a competitor is named AND a dispute cue is present.
                named = any(c in low for c in self.competitors)
                if named and any(rx.search(text) for rx in rule.regexes):
                    return rule.id
                continue
            if any(rx.search(text) for rx in rule.regexes):
                return rule.id
        return None
