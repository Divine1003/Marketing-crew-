"""console/canon.py — admin edits the structured canon (Stream C).

Products, customers, per-scope consent, claims, campaigns, awareness days. Every function here
requires an admin actor: "agents propose, only an admin writes canon" is enforced at this layer AND,
in production, by the `crew_agent` grant (see db/migrations/0001_init.sql). An agent never reaches
these functions — its only path to change canon is a proposal (see console/proposals.py).

Note the deliberate defaults: a new product is not mentionable, a new customer may not be named. A
human turns each on. Marking a customer former stops every agent naming them from that day; posts
already published stay up (nothing here touches content_item).
"""
from __future__ import annotations

from auth import require_admin


def add_customer(ledger, actor, *, legal_name: str, display_name: str | None = None,
                 state: str = "prospect", since: str | None = None,
                 may_name: bool = False, may_describe_unnamed: bool = False,
                 how_agreed: str | None = None, evidence_url: str | None = None) -> str:
    require_admin(actor)
    cid = ledger.add_customer(legal_name=legal_name, display_name=display_name, state=state,
                              since=since, may_name=may_name, may_describe_unnamed=may_describe_unnamed,
                              how_agreed=how_agreed, evidence_url=evidence_url)
    ledger.add_audit(action="add_customer", target=cid, by=actor.get("role"))
    return cid


def mark_customer_former(ledger, actor, customer_id, *, until: str) -> None:
    """Every agent stops naming them from `until`. Published posts stay up."""
    require_admin(actor)
    ledger.update_customer(customer_id, state="former", until=until)
    ledger.add_audit(action="mark_customer_former", target=customer_id, by=actor.get("role"))


def set_customer_consent(ledger, actor, customer_id, *, scope: str, granted: bool) -> None:
    require_admin(actor)
    ledger.customer_consent.append({"id": ledger._id("con"), "customer_id": customer_id,
                                    "scope": scope, "granted": granted,
                                    "granted_at": "now" if granted else None, "revoked_at": None})
    ledger.add_audit(action="set_consent", target=f"{customer_id}:{scope}", by=actor.get("role"))


def set_product(ledger, actor, *, product_id: str | None = None, name: str | None = None,
                status: str | None = None, may_mention: bool | None = None,
                description_line: str | None = None, hold_until: str | None = None) -> str:
    """Add or update a product. Status and may_mention are different questions."""
    require_admin(actor)
    row = {k: v for k, v in dict(id=product_id, name=name, status=status, may_mention=may_mention,
                                 description_line=description_line, hold_until=hold_until).items()
           if v is not None}
    pid = ledger.upsert_product(**row)
    ledger.add_audit(action="set_product", target=pid, by=actor.get("role"))
    return pid


def add_claim(ledger, actor, *, text: str, type: str, product_id: str | None = None,
              period_start: str | None = None, period_end: str | None = None,
              active: bool = True) -> str:
    """An admin approving a claim is what makes it usable. Admin-added claims default active."""
    require_admin(actor)
    cid = ledger.add_approved_claim(text=text, type=type, product_id=product_id,
                                    period_start=period_start, period_end=period_end,
                                    active=active, approved_by=actor.get("role"), approved_at="now")
    ledger.add_audit(action="add_claim", target=cid, by=actor.get("role"))
    return cid


def add_campaign(ledger, actor, *, name: str, owner_handle: str, ends_on: str,
                 objective: str | None = None, starts_on: str | None = None) -> str:
    """Every campaign has an owner and an end date, or it haunts the crew forever."""
    require_admin(actor)
    if not owner_handle or not ends_on:
        raise ValueError("a campaign needs an owner and an end date")
    return ledger.add_campaign(name=name, owner_handle=owner_handle, ends_on=ends_on,
                               objective=objective, starts_on=starts_on)


def add_awareness_day(ledger, actor, *, name: str, date: str, audience_hint: str | None = None,
                      notes: str | None = None) -> str:
    """Awareness days default to a FLAG gate — they invite clinical claims by their nature."""
    require_admin(actor)
    return ledger.add_calendar_event(name=name, date=date, kind="awareness",
                                     audience_hint=audience_hint, default_gate="flag", notes=notes)
