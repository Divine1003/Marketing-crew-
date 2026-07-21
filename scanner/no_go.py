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
UNKNOWN_PRODUCT_RULE = "claim.unknown_product"


def _norm(s: str) -> str:
    """Lowercase and strip all whitespace, so 'myNeo Health' == 'myNeoHealth'."""
    return re.sub(r"\s+", "", (s or "")).lower()


def _load_claims_policy() -> dict | None:
    """Claims-accuracy policy from canon/approved_claims.md.

    The gate reads the fenced ```yaml block in that file: the set of real product
    names, a pattern that finds brand-style (Neo-family) product names in a draft,
    and per-product forbidden assertions. Returns a processed dict, or None if the
    file/block is absent or unparseable (in which case the claims check is a no-op
    and existing behaviour is unchanged)."""
    path = HERE.parent / "canon" / "approved_claims.md"
    try:
        if not path.exists():
            return None
        md = path.read_text(encoding="utf-8")
        m = re.search(r"```yaml\s*(.*?)```", md, re.S)
        if not m:
            return None
        data = yaml.safe_load(m.group(1)) or {}
        name_pat = data.get("product_name_pattern")
        rules = [
            {
                "id": r.get("id", "claim.unspecified"),
                "subject": r.get("subject", ""),
                "when_present": (r.get("when_present") or "").lower(),
                "forbid": [re.compile(p, re.IGNORECASE) for p in r.get("forbid", [])],
                "reason": " ".join((r.get("reason") or "").split()),
            }
            for r in data.get("rules", [])
        ]
        return {
            "approved": {_norm(n) for n in data.get("approved_products", [])},
            # product names are CamelCase-sensitive on purpose (no IGNORECASE)
            "name_re": re.compile(name_pat) if name_pat else None,
            "rules": rules,
        }
    except Exception:
        return None


@dataclass
class NoGoRule:
    id: str
    description: str
    regexes: list[re.Pattern]


class NoGoScreen:
    def __init__(self, rules: list[NoGoRule], competitors: list[str], claims: dict | None = None):
        self.rules = rules
        self.competitors = [c.lower() for c in competitors]
        self.claims = claims          # claims-accuracy policy (None => claims check is a no-op)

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
        return cls(rules, competitors or [], claims=_load_claims_policy())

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

    def unapproved_claims(self, text: str) -> list[dict]:
        """Claims-accuracy dimension: every product/platform claim in `text` that has
        no supporting entry in canon/approved_claims.md. Each item is
        {id, subject, snippet, reason}. Empty list means clean (or no policy loaded).

        Two checks: (1) a brand-style product name that is not in the approved suite is
        a fabricated product (e.g. "Neo PrimaryCare"); (2) a per-product forbidden
        assertion (e.g. NeoInsure + "claims", NeoPharmacy + "coming soon") that no
        approved entry permits. It names the offending claim; it never guesses one true."""
        issues: list[dict] = []
        if not text or not self.claims:
            return issues
        seen: set = set()
        low = text.lower()

        name_re = self.claims.get("name_re")
        approved = self.claims.get("approved", set())
        if name_re:
            for m in name_re.finditer(text):
                raw = re.sub(r"\s+", " ", m.group(0)).strip()
                key = _norm(raw)
                if key in approved or ("prod", key) in seen:
                    continue
                seen.add(("prod", key))
                issues.append({
                    "id": UNKNOWN_PRODUCT_RULE,
                    "subject": raw,
                    "snippet": raw,
                    "reason": (f"names a product '{raw}' with no entry in approved_claims.md — "
                               "no such product exists in the approved suite. Block; route to a human."),
                })

        for rule in self.claims.get("rules", []):
            trigger = rule["when_present"]
            if trigger and trigger not in low:
                continue                    # judge a claim only against the product it is about
            for rx in rule["forbid"]:
                m = rx.search(text)
                if not m:
                    continue
                key = (rule["id"], m.group(0).lower())
                if key in seen:
                    continue
                seen.add(key)
                issues.append({
                    "id": rule["id"],
                    "subject": rule["subject"],
                    "snippet": m.group(0),
                    "reason": rule["reason"],
                })
        return issues

    def screen(self, text: str) -> dict:
        """Full gate: the deterministic no-go topic check PLUS the claims-accuracy
        check. Returns {'no_go': rule_id|None, 'claims': [...], 'blocked': bool}.
        `blocked` is True if either dimension fires. Existing callers may keep using
        check(); this is the richer entry point once claims accuracy matters."""
        no_go = self.check(text)
        claims = self.unapproved_claims(text)
        return {"no_go": no_go, "claims": claims, "blocked": bool(no_go or claims)}
