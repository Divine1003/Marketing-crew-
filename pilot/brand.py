"""pilot/brand.py — load the Plural Health brand profile from canon/brand.yaml.

Single source of truth for the brand: name, product suite, positioning, competitors.
Edit canon/brand.yaml (not code or prompts) to change any of these.
"""
from __future__ import annotations

from pathlib import Path

_BRAND_FILE = Path(__file__).resolve().parents[1] / "canon" / "brand.yaml"


def _load() -> dict:
    try:
        import yaml
        return yaml.safe_load(_BRAND_FILE.read_text(encoding="utf-8")) or {}
    except Exception:
        return {}


_DATA = _load()

NAME: str = _DATA.get("name", "Plural Health")
HOME_MARKET: str = _DATA.get("home_market", "Nigeria and Africa")
POSITIONING: str = (_DATA.get("positioning", "") or "").strip()
PRODUCTS: list[dict] = _DATA.get("products", []) or []
_COMPETITORS = _DATA.get("competitors", []) or []


def _line_label(key: str) -> str:
    return {"ehr_hospital": "EHR & hospital", "primary_care": "Primary care",
            "insurance_claims": "Insurance & claims", "patient_app_telemedicine": "Patient app & telemedicine",
            "pharmacy": "Pharmacy"}.get(key, key.replace("_", " ").title())


def competitors_flat() -> list[str]:
    """De-duplicated flat list of every competitor across product lines."""
    seen, out = set(), []
    groups = _COMPETITORS.values() if isinstance(_COMPETITORS, dict) else [_COMPETITORS]
    for group in groups:
        for name in group or []:
            if name and name not in seen:
                seen.add(name); out.append(name)
    return out


def competitors_block() -> str:
    """Competitors grouped by product line, e.g. 'EHR & hospital: A, B; Insurance & claims: C'."""
    if isinstance(_COMPETITORS, dict):
        return "; ".join(f"{_line_label(k)}: {', '.join(v)}" for k, v in _COMPETITORS.items() if v)
    return ", ".join(_COMPETITORS)


# Backward-compatible flat list
COMPETITORS: list[str] = competitors_flat()


PERSONAS: list[str] = _DATA.get("personas", []) or []


def products_line() -> str:
    """Products annotated with status, e.g. 'NeoEHR (...), NeoPharmacy (...) [ACTIVE BETA — ...]'."""
    tags = {"beta": " [ACTIVE BETA — invite users to join the free beta; never 'coming soon']",
            "live": ""}
    parts = []
    for p in PRODUCTS:
        name = p.get("name")
        if not name:
            continue
        tag = tags.get((p.get("status") or "live").lower(), f" [{(p.get('status') or '').upper()}]")
        parts.append(f"{name} ({p['what']}){tag}" if p.get("what") else f"{name}{tag}")
    return ", ".join(parts)


def product_names() -> list[str]:
    return [p["name"] for p in PRODUCTS if p.get("name")]


def beta_names() -> list[str]:
    return [p["name"] for p in PRODUCTS if p.get("name") and p.get("status") == "beta"]


def personas_line() -> str:
    return ", ".join(PERSONAS)
