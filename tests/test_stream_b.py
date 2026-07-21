#!/usr/bin/env python3
"""tests/test_stream_b.py — Stream B acceptance, offline (fake ledger + mock transport).

Proves §8 Stream B "done when":
  • a call routes through the gateway proxy (URL + resolved alias), with the decisions.md §5
    routing table (guardian->judge, scout->scan, art_director->vision, ...);
  • swapping the alias a role points at runs unchanged (no call-site change);
  • the gate helpers refuse a building product, an unnameable customer and an unknown-rights asset,
    each with a reason.

Live-DB items (the real Postgres-backed ledger) are PENDING Track 0 — see run-states/stream-b.md.
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("crew", "tests/fakes", "tests/fixtures", "db"):
    sys.path.insert(0, str(ROOT / sub))

import config as cfg
import gates
from model import ModelClient, MockTransport
from fake_ledger import FakeLedger

PASS = FAIL = 0
ON = date(2026, 7, 15)


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print(f"  ok    {name}")
    else:
        FAIL += 1; print(f"  FAIL  {name}  {detail}")


# ── routing through the gateway ──────────────────────────────────────────────
def _route(role):
    mt = MockTransport([MockTransport.text("ok")])
    ModelClient(transport=mt).complete(role=role, messages=[{"role": "user", "content": "x"}], system="s")
    return mt.requests[0]


def test_routes_through_gateway():
    req = _route("guardian")
    check("routing: call hits the gateway /v1/messages endpoint", req["url"].endswith("/v1/messages"), req["url"])
    check("routing: gateway base is the ANTHROPIC_BASE_URL seam", req["url"].startswith(cfg.GATEWAY_BASE_URL))
    check("routing: request carries the anthropic-version header", "anthropic-version" in req["headers"])


def test_routing_table():
    # decisions.md §5: guardian/analyst -> judge; researcher/editor/responder -> draft;
    # scout -> scan; art_director -> vision.
    check("route: guardian -> judge tier", _route("guardian")["body"]["model"] == cfg.ROLE_ALIASES["judge"])
    check("route: analyst -> judge tier", _route("analyst")["body"]["model"] == cfg.ROLE_ALIASES["judge"])
    check("route: editor -> draft tier", _route("editor")["body"]["model"] == cfg.ROLE_ALIASES["draft"])
    check("route: scout -> scan tier", _route("scout")["body"]["model"] == cfg.ROLE_ALIASES["scan"])
    check("route: art_director -> vision tier", _route("art_director")["body"]["model"] == cfg.ROLE_ALIASES["vision"])


def test_alias_swap_unchanged():
    original = cfg.ROLE_ALIASES["guardian"]
    try:
        cfg.ROLE_ALIASES["guardian"] = "local-llama"          # repoint the alias, no call-site change
        req = _route("guardian")
        check("swap: repointed alias flows through unchanged", req["body"]["model"] == "local-llama")
        # a non-Claude alias clamps Claude-only capabilities away
        caps = cfg.capabilities_for("local-llama")
        check("swap: non-Claude alias reports no Claude-only features",
              caps.provider == "other" and caps.prompt_caching is False)
    finally:
        cfg.ROLE_ALIASES["guardian"] = original


def test_capability_clamp():
    # crew-judge supports thinking; a request asking for it should send it.
    from model import CallOptions
    mt = MockTransport([MockTransport.text("ok")])
    ModelClient(transport=mt).complete(role="judge", messages=[{"role": "user", "content": "x"}],
                                       system="s", options=CallOptions(extended_thinking=True))
    check("caps: thinking sent for a thinking-capable alias", "thinking" in mt.requests[0]["body"])
    # crew-scan does not support thinking; the same request must NOT send it.
    mt2 = MockTransport([MockTransport.text("ok")])
    ModelClient(transport=mt2).complete(role="scan", messages=[{"role": "user", "content": "x"}],
                                        system="s", options=CallOptions(extended_thinking=True))
    check("caps: thinking clamped away for a non-thinking alias", "thinking" not in mt2.requests[0]["body"])


# ── gate helpers, enforced in code ───────────────────────────────────────────
def _denies(name, d):
    check(name, d.allowed is False and bool(d.reason), repr(d))


def test_gates_refuse():
    led = FakeLedger()
    # the three the plan names explicitly
    _denies("gate: building product (under embargo) is refused",
            gates.may_mention_product(led, "prod-building", ON))
    _denies("gate: unmentionable product is refused",
            gates.may_mention_product(led, "prod-unmentionable", ON))
    _denies("gate: unnameable customer is refused", gates.may_name_customer(led, "cust-noname-nodesc", ON))
    _denies("gate: unknown-rights asset is refused", gates.may_use_asset(led, "asset-unknown", ON))
    # and they still PASS the clean cases
    check("gate: live product is mentionable", gates.may_mention_product(led, "prod-live", ON).allowed)
    check("gate: nameable customer passes", gates.may_name_customer(led, "cust-nameable", ON).allowed)
    check("gate: cleared asset passes", gates.may_use_asset(led, "asset-cleared", ON).allowed)


def test_gates_edges():
    led = FakeLedger()
    _denies("gate: former customer refused", gates.may_name_customer(led, "cust-former", ON))
    _denies("gate: missing customer refused (fail closed)", gates.may_name_customer(led, "nope", ON))
    check("gate: describe-only customer may be identified",
          gates.may_identify_customer(led, "cust-noname-desc", ON).allowed)
    _denies("gate: neither-name-nor-describe customer cannot be identified",
            gates.may_identify_customer(led, "cust-noname-nodesc", ON))
    check("gate: nameable for the live product",
          gates.may_name_customer_for_product(led, "cust-twoproduct", "prod-live", ON).allowed)
    _denies("gate: NOT nameable for the designed product",
            gates.may_name_customer_for_product(led, "cust-twoproduct", "prod-designed", ON))
    _denies("gate: person-without-release asset refused", gates.may_use_asset(led, "asset-person-norelease", ON))
    check("gate: generated asset passes", gates.may_use_asset(led, "asset-generated", ON).allowed)


def test_is_approved_claim():
    led = FakeLedger()
    check("claim: active in-period claim approved",
          gates.is_approved_claim(led, "NeoEHR keeps working offline and syncs when the connection returns.", ON).allowed)
    _denies("claim: pending (active=false) refused",
            gates.is_approved_claim(led, "Plural holds one identity for a patient across the platform.", ON))
    _denies("claim: expired refused",
            gates.is_approved_claim(led, "Over 40,000 health facilities operate in Nigeria.", ON))
    _denies("claim: nonexistent refused",
            gates.is_approved_claim(led, "NeoInsure processes and adjudicates claims end to end.", ON))
    _denies("claim: wrong type refused",
            gates.is_approved_claim(led, "NeoEHR keeps working offline and syncs when the connection returns.", ON, claim_type="world"))


def test_decision_invariant():
    ok = False
    try:
        gates.Decision(allowed=False, reason="")
    except ValueError:
        ok = True
    check("Decision: a denial must carry a reason", ok)


def main() -> int:
    print("Stream B — offline acceptance\n")
    print("gateway routing:");    test_routes_through_gateway()
    print("routing table (§5):"); test_routing_table()
    print("alias swap:");         test_alias_swap_unchanged()
    print("capability clamp:");   test_capability_clamp()
    print("gates refuse:");       test_gates_refuse()
    print("gate edges:");         test_gates_edges()
    print("approved claim:");     test_is_approved_claim()
    print("decision invariant:"); test_decision_invariant()
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
