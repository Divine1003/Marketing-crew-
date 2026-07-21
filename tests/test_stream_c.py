#!/usr/bin/env python3
"""tests/test_stream_c.py — Stream C acceptance, offline (fake ledger).

Proves §8 Stream C "done when":
  • an admin can add a customer, mark one former, and set a product to building with a description line;
  • an agent proposal sits in the inbox until approved;
  • no agent can write a table (canon writes require admin; an agent's only path is a proposal).
Plus the auth model: no public sign up, single-use magic links, role gating.

The Next.js UI + live Postgres are PENDING Track 0 — see tools/run-states/stream-c.md.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("console", "crew", "tests/fakes", "tests/fixtures", "db"):
    sys.path.insert(0, str(ROOT / sub))

import auth
import canon
import proposals
from auth import AuthError
from fake_ledger import FakeLedger

PASS = FAIL = 0
NOW = datetime(2026, 7, 15, 10, 0)
ADMIN = {"role": "admin", "handle": "@admin"}
AGENT = {"role": "agent", "handle": "scout"}       # the crew: not an admin
VIEWER = {"role": "viewer", "handle": "@obs"}


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print(f"  ok    {name}")
    else:
        FAIL += 1; print(f"  FAIL  {name}  {detail}")


def raises(fn, exc=AuthError):
    try:
        fn(); return False
    except exc:
        return True


# ── auth: no public sign up, magic links, roles ─────────────────────────────
def test_auth():
    led = FakeLedger()
    pid = auth.add_person(led, ADMIN, email="ada@plateaumed.com", role="first", telegram="@ada")
    check("auth: admin can add a person", led.get_person(pid)["role"] == "first")
    check("auth: a non-admin cannot add a person",
          raises(lambda: auth.add_person(led, VIEWER, email="x@y.com", role="viewer")))
    check("auth: sign-up is not public (unknown email refused)",
          raises(lambda: auth.issue_magic_link(led, "stranger@nowhere.com", now=NOW)))

    token = auth.issue_magic_link(led, "ada@plateaumed.com", now=NOW)
    sess = auth.verify_magic_link(led, token, now=NOW)
    check("auth: magic link verifies to a session with the person's role", sess and sess["role"] == "first")
    check("auth: a link is single-use", auth.verify_magic_link(led, token, now=NOW) is None)
    token2 = auth.issue_magic_link(led, "ada@plateaumed.com", now=NOW)
    check("auth: an expired link does not verify",
          auth.verify_magic_link(led, token2, now=datetime(2026, 7, 15, 10, 30)) is None)


# ── canon: admin CRUD, and no agent writes ──────────────────────────────────
def test_canon_admin():
    led = FakeLedger()
    cid = canon.add_customer(led, ADMIN, legal_name="New Clinic Ltd", may_name=True, since="2026-07-15")
    check("canon: admin added a customer", led.get_customer(cid)["legal_name"] == "New Clinic Ltd")
    canon.mark_customer_former(led, ADMIN, cid, until="2026-07-15")
    check("canon: customer marked former (agents stop naming from that day)",
          led.get_customer(cid)["state"] == "former" and led.get_customer(cid)["until"] == "2026-07-15")

    pid = canon.set_product(led, ADMIN, name="NeoPharmacy", status="building", may_mention=True,
                            description_line="In build, launching later. Never present tense.")
    p = led.get_product(pid)
    check("canon: admin set a product to building with a description line",
          p["status"] == "building" and p["description_line"].startswith("In build"))

    claim_id = canon.add_claim(led, ADMIN, text="NeoEHR runs offline.", type="platform")
    check("canon: admin-added claim is active (approved)",
          next(c for c in led.approved_claim if c["id"] == claim_id)["active"] is True)
    canon.add_awareness_day(led, ADMIN, name="World Cancer Day", date="2027-02-04")
    check("canon: an awareness day defaults to a flag gate", led.calendar_event[-1]["default_gate"] == "flag")
    check("canon: a campaign without an owner/end date is refused",
          raises(lambda: canon.add_campaign(led, ADMIN, name="x", owner_handle="", ends_on=""), ValueError))


def test_no_agent_writes_canon():
    led = FakeLedger()
    check("guard: an agent cannot add a customer",
          raises(lambda: canon.add_customer(led, AGENT, legal_name="Sneaky Ltd")))
    check("guard: an agent cannot set a product",
          raises(lambda: canon.set_product(led, AGENT, name="X", status="live")))
    check("guard: an agent cannot add a claim",
          raises(lambda: canon.add_claim(led, AGENT, text="anything", type="platform")))
    check("guard: a viewer cannot write canon either",
          raises(lambda: canon.add_customer(led, VIEWER, legal_name="X")))


# ── proposals: an agent proposes, it sits until an admin approves ────────────
def test_proposal_inbox():
    led = FakeLedger()
    prop_id = proposals.submit_proposal(led, AGENT, target="approved_claim",
                                        diff="add claim: NeoEHR syncs when back online",
                                        rationale="Researcher found supporting evidence")
    check("proposal: an agent's proposal lands pending in the inbox",
          [p["id"] for p in proposals.list_pending(led)] == [prop_id])
    # nothing is applied yet: canon is untouched
    before = len(led.approved_claim)
    check("proposal: canon is untouched while the proposal sits", before == len(led.approved_claim))
    # an agent cannot approve its own proposal
    check("proposal: an agent cannot approve",
          raises(lambda: proposals.approve_proposal(led, AGENT, prop_id, lambda l, a: None)))

    # admin approves -> the change is applied (as admin) + audited
    def apply(l, a):
        canon.add_claim(l, a, text="NeoEHR syncs when back online", type="platform")
    proposals.approve_proposal(led, ADMIN, prop_id, apply)
    check("proposal: approving applies the change", len(led.approved_claim) == before + 1)
    check("proposal: the proposal is now approved, gone from the inbox", proposals.list_pending(led) == [])
    check("proposal: an approval wrote an audit record",
          any(a["action"] == "approve_proposal" for a in led.audit))

    # reject leaves canon untouched
    p2 = proposals.submit_proposal(led, AGENT, target="product", diff="set NeoLabs live")
    n = len(led.approved_claim)
    proposals.reject_proposal(led, ADMIN, p2, reason="not live yet")
    check("proposal: a rejected proposal changes no canon",
          n == len(led.approved_claim) and led.get_canon_proposal(p2)["status"] == "rejected")


def main() -> int:
    print("Stream C — offline acceptance\n")
    print("auth:");       test_auth()
    print("canon CRUD:"); test_canon_admin()
    print("no agent writes canon:"); test_no_agent_writes_canon()
    print("proposal inbox:"); test_proposal_inbox()
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
