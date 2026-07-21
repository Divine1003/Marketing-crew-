"""crew/gates.py — the gate helpers, enforced in code (Stream B).

The plan is emphatic: these are code, never a prompt. A prompt can be reasoned around; a function
that returns Decision(allowed=False) cannot. Every helper reads canon through a `ledger` (any object
with the §7 read methods — the real Postgres ledger or tests/fakes/fake_ledger.py) and takes an
`on_date` so the same draft grades identically in a test, a backfill and a live run.

The one rule that governs all of them: **fail closed.** Missing row, may_mention/may_name false,
former customer, expired period, unknown rights, null anything → Decision(allowed=False, reason=...).
There is no default-yes. `reason` is never empty on a denial, because Guardian puts it on the card.

`is_approved_claim` is a lookup against the approved_claim table (ledger.lookup_claim), never a
similarity search. Only an `active` row, in period, counts.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

_USABLE_RIGHTS = {"cleared", "generated"}


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str = ""

    def __post_init__(self):
        if not self.allowed and not self.reason:
            raise ValueError("a denial must carry a reason (Guardian shows it to a person)")


def _d(v):
    return date.fromisoformat(v) if isinstance(v, str) else v


def _no(reason: str) -> Decision:
    return Decision(False, reason)


# ── products ──────────────────────────────────────────────────────────────────
def may_mention_product(ledger, product_id, on_date: date) -> Decision:
    p = ledger.get_product(product_id)
    if not p:
        return _no(f"no product row for {product_id!r}")
    if not p.get("may_mention"):
        return _no(f"product {p.get('name', product_id)!r} is not mentionable (may_mention false)")
    if p.get("status") == "retired":
        return _no(f"product {p.get('name', product_id)!r} is retired")
    hold = _d(p.get("hold_until"))
    if hold and on_date < hold:
        return _no(f"product {p.get('name', product_id)!r} is under embargo until {hold.isoformat()}")
    return Decision(True)


def describe_product_as(ledger, product_id) -> str:
    """Return the product's description_line verbatim — the sentence Editor must write within.
    Raises if the product is missing or has no line (there is no safe default description)."""
    p = ledger.get_product(product_id)
    if not p or not p.get("description_line"):
        raise ValueError(f"no description_line for product {product_id!r}; do not describe it")
    return p["description_line"]


# ── customers ─────────────────────────────────────────────────────────────────
def _customer_in_period(c: dict, on_date: date) -> Decision | None:
    """Shared fail-closed period check. Returns a denial, or None if the row is in period."""
    if c.get("state") == "former":
        return _no(f"{c.get('legal_name', 'customer')!r} is a former customer")
    u = _d(c.get("until"))
    if u and on_date > u:
        return _no(f"{c.get('legal_name', 'customer')!r} relationship ended {u.isoformat()}")
    return None


def may_name_customer(ledger, customer_id, on_date: date) -> Decision:
    c = ledger.get_customer(customer_id)
    if not c:
        return _no(f"no customer row for {customer_id!r}")
    expired = _customer_in_period(c, on_date)
    if expired:
        return expired
    if not c.get("may_name"):
        return _no(f"{c.get('legal_name', customer_id)!r} may not be named (may_name false)")
    return Decision(True)


def may_identify_customer(ledger, customer_id, on_date: date) -> Decision:
    """Identify = name them OR describe them without a name. Denied only if we may do neither."""
    c = ledger.get_customer(customer_id)
    if not c:
        return _no(f"no customer row for {customer_id!r}")
    expired = _customer_in_period(c, on_date)
    if expired:
        return expired
    if c.get("may_name") or c.get("may_describe_unnamed"):
        return Decision(True)
    return _no(f"{c.get('legal_name', customer_id)!r} may be neither named nor described")


def may_name_customer_for_product(ledger, customer_id, product_id, on_date: date) -> Decision:
    base = may_name_customer(ledger, customer_id, on_date)
    if not base.allowed:
        return base
    cp = ledger.get_customer_product(customer_id, product_id)
    if not cp:
        return _no(f"no customer_product link for {customer_id!r}+{product_id!r}")
    if not cp.get("may_name_this"):
        return _no(f"customer {customer_id!r} may not be named for product {product_id!r}")
    return Decision(True)


# ── assets ────────────────────────────────────────────────────────────────────
def may_use_asset(ledger, asset_id, on_date: date | None = None) -> Decision:
    a = ledger.get_asset(asset_id)
    if not a:
        return _no(f"no asset row for {asset_id!r}")
    rights = a.get("rights", "unknown")
    if rights not in _USABLE_RIGHTS:
        return _no(f"asset {asset_id!r} has rights {rights!r} (unusable; unknown rights are unreachable)")
    if a.get("people_visible") and not a.get("release_on_file"):
        return _no(f"asset {asset_id!r} shows a person with no release on file")
    return Decision(True)


# ── claims ────────────────────────────────────────────────────────────────────
def is_approved_claim(ledger, text, on_date: date, claim_type: str | None = None) -> Decision:
    """Lookup against approved_claim, never a similarity search. Denied unless a matching row is
    active AND in period (AND of the right type, if given). Names the claim in the reason."""
    row = ledger.lookup_claim(text)
    if not row:
        return _no(f"claim has no approved source: {text[:60]!r}")
    if claim_type and row.get("type") != claim_type:
        return _no(f"claim is type {row.get('type')!r}, not {claim_type!r}: {text[:60]!r}")
    if not row.get("active"):
        return _no(f"claim exists but is not approved (active=false): {text[:60]!r}")
    ps, pe = _d(row.get("period_start")), _d(row.get("period_end"))
    if ps and on_date < ps:
        return _no(f"claim approval starts {ps.isoformat()}: {text[:60]!r}")
    if pe and on_date > pe:
        return _no(f"claim approval lapsed {pe.isoformat()}: {text[:60]!r}")
    return Decision(True)
