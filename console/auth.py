"""console/auth.py — sign in by link, people and roles (Stream C).

No passwords. No public sign up. An admin adds a person (email + Telegram handle + role); that person
gets a magic link and signs in. A link is short-lived and single-use. Only a known, active person can
be issued one — an unknown email is not a sign-up, it is a no-op with a clear error.

Roles: admin, first (approver, throughput), second (approver, risk), viewer (look only).

Pure domain logic over a ledger (the real Postgres one or tests/fakes/fake_ledger.py). The Next.js
UI is a thin layer over this; it is PENDING Track 0 (needs a running server + DB).
"""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta

ROLES = {"admin", "first", "second", "viewer"}
LINK_TTL_MINUTES = 15


class AuthError(Exception):
    pass


def require_admin(actor: dict | None) -> None:
    """The one gate the whole console leans on. Anything that changes canon calls this first."""
    if not actor or actor.get("role") != "admin":
        raise AuthError("only an admin may do this")


def add_person(ledger, actor, *, email: str, role: str, telegram: str | None = None) -> str:
    """Admin adds a person. This is the ONLY way in — there is no public sign up."""
    require_admin(actor)
    if role not in ROLES:
        raise AuthError(f"unknown role {role!r}")
    if ledger.get_person_by_email(email):
        raise AuthError(f"{email} already has access")
    return ledger.add_person(email=email, telegram=telegram, role=role)


def issue_magic_link(ledger, email: str, *, now: datetime) -> str:
    """Issue a single-use link to a KNOWN, active person. An unknown email is refused, not signed up."""
    p = ledger.get_person_by_email(email)
    if not p or not p.get("active"):
        raise AuthError("no account for that email; sign-up is not public")
    token = secrets.token_urlsafe(24)
    ledger.store_magic_link(token=token, person_id=p["id"], expires_at=now + timedelta(minutes=LINK_TTL_MINUTES))
    return token


def verify_magic_link(ledger, token: str, *, now: datetime) -> dict | None:
    """Verify a link and open a session. Returns {person_id, role, email} or None (expired/used/unknown)."""
    ml = ledger.get_magic_link(token)
    if not ml or ml.get("used") or ml["expires_at"] < now:
        return None
    p = ledger.get_person(ml["person_id"])
    if not p or not p.get("active"):
        return None
    ledger.mark_magic_link_used(token)
    return {"person_id": p["id"], "role": p["role"], "email": p["email"]}
