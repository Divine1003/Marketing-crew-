#!/usr/bin/env python3
"""tests/test_stream_a.py — Stream A acceptance, offline (no database, fake ledger).

Proves the parts of Stream A's "done when" that can be proven without live Postgres or Drive:
  • the §7 fixtures + fake run with no DB;
  • a Drive file outside a known folder lands with unknown rights and is unreachable;
  • a customer with may_name false cannot be named by any code path (fail closed);
  • claims seeded from canon/approved_claims.md land active=false (Guardian blocks until approved);
  • the migration is structurally §7 (enums, tables, the ~24 content_item columns);
  • scheduled XOR posted holds.

Live-DB items (apply the migration, crew_agent cannot write canon, corpus is searchable) need the
Postgres + embeddings that Track 0 provisions and are PENDING — see tools/run-states/stream-a.md.
"""
from __future__ import annotations

import re
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("db", "tests/fakes", "tests/fixtures"):
    sys.path.insert(0, str(ROOT / sub))

from fake_ledger import FakeLedger
import fixtures as fx
from drive_rights import folder_class_to_rights

PASS = FAIL = 0
ON = date(2026, 7, 15)


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print(f"  ok    {name}")
    else:
        FAIL += 1; print(f"  FAIL  {name}  {detail}")


def test_fixtures_shape():
    led = FakeLedger()
    p = led.get_product("prod-building")
    check("product: status and may_mention are separate", p["status"] == "building" and p["may_mention"] is True)
    check("product: unmentionable product exists (may_mention false)",
          led.get_product("prod-unmentionable")["may_mention"] is False)
    check("customer: may_name on the row", led.get_customer("cust-nameable")["may_name"] is True)
    check("consent: per-scope grants (name granted, numbers not)",
          led.consent_for("cust-nameable", "name")["granted"] is True
          and led.consent_for("cust-nameable", "numbers")["granted"] is False)


def test_naming_fail_closed():
    led = FakeLedger()
    check("name: nameable customer may be named", led.may_name("cust-nameable", ON) is True)
    check("name: may_name=false cannot be named", led.may_name("cust-noname-nodesc", ON) is False)
    check("name: former customer cannot be named", led.may_name("cust-former", ON) is False)
    check("name: missing customer cannot be named (fail closed)", led.may_name("nope", ON) is False)
    check("name/product: nameable for the live product",
          led.may_name_for_product("cust-twoproduct", "prod-live", ON) is True)
    check("name/product: NOT nameable for the designed product",
          led.may_name_for_product("cust-twoproduct", "prod-designed", ON) is False)


def test_drive_rights():
    check("drive: cleared folder -> cleared", folder_class_to_rights("cleared") == "cleared")
    check("drive: needs-release folder -> needs_release", folder_class_to_rights("needs-release") == "needs_release")
    check("drive: unknown folder -> unknown", folder_class_to_rights("marketing-final") == "unknown")
    check("drive: no folder -> unknown", folder_class_to_rights(None) == "unknown")

    led = FakeLedger()
    check("asset: cleared asset is reachable", led.may_use_asset("asset-cleared") is True)
    check("asset: unknown-folder asset is unreachable", led.may_use_asset("asset-unknown") is False)
    check("asset: generated asset is reachable", led.may_use_asset("asset-generated") is True)
    check("asset: person without release is unreachable", led.may_use_asset("asset-person-norelease") is False)

    # a synced Drive file outside a known folder lands unreachable
    aid = led.sync_drive_file(drive_file_id="x9", folder_class="random-dump")
    check("drive sync: stray-folder file lands unknown + unreachable",
          led.get_asset(aid)["rights"] == "unknown" and led.may_use_asset(aid) is False)


def test_claim_seeding():
    led = FakeLedger()
    parsed = led.seed_approved_claims(ROOT / "canon" / "approved_claims.md")
    check("seed: PC/WC claims parsed out of the markdown", len(parsed["claims"]) >= 20)
    check("seed: CC customer-claims kept separate, not seeded as approved_claim",
          len(parsed["customer_claims"]) >= 1)
    check("seed: every seeded claim lands active=false (Guardian blocks until approved)",
          all(c["active"] is False for c in parsed["claims"]))
    # lookups are fail-closed: active+in-period passes, pending/expired/nonexistent do not
    check("claim: active in-period claim is found",
          led.find_approved_claim("NeoEHR keeps working offline and syncs when the connection returns.", on=ON) is not None)
    check("claim: pending (active=false) claim is not found",
          led.find_approved_claim("Plural holds one identity for a patient across the platform.", on=ON) is None)
    check("claim: expired claim is not found",
          led.find_approved_claim("Over 40,000 health facilities operate in Nigeria.", on=ON) is None)
    check("claim: nonexistent claim is not found", led.find_approved_claim(fx.NONEXISTENT_CLAIM, on=ON) is None)


def test_schedule_xor_post():
    led = FakeLedger()
    cid = led.create_content_item(kind="reply", platform="x", audience="trade")
    led.record_posted(cid, posted_url="https://x.com/ada/status/1", by="@ada")
    ok = False
    try:
        led.record_scheduled(cid, scheduled_for=datetime(2026, 7, 16, 9, 0), by="@ada")
    except ValueError:
        ok = True
    check("content_item: cannot schedule an already-posted item (schedule XOR post)", ok)
    led.attach_external_post_id(cid, "x_123")
    check("content_item: external post id attaches after posting", led.content_item[cid]["external_post_id"] == "x_123")


def test_migration_is_section_7():
    sql = (ROOT / "db" / "migrations" / "0001_init.sql").read_text(encoding="utf-8")
    for enum in ("audience", "pillar", "gate_state", "product_status", "customer_state",
                 "claim_type", "approver_role", "review_scope", "item_state", "lead_stage"):
        check(f"migration: enum {enum}", f"CREATE TYPE {enum} " in sql)
    for tbl in ("product", "customer", "customer_consent", "customer_product", "approved_claim",
                "asset", "campaign", "calendar_event", "approver", "canon_proposal",
                "research_brief", "suggestion", "review_feedback", "lead", "rota", "proposal",
                "content_item", "content_media", "target"):
        check(f"migration: table {tbl}", f"CREATE TABLE IF NOT EXISTS {tbl} " in sql)
    for col in ("suggestion_id", "second_approver_required", "link_pending", "resolve_attempts",
                "revision_count", "external_post_id", "risk_class"):
        check(f"migration: content_item column {col}", col in sql)
    check("migration: target.audience NOT NULL", re.search(r"audience\s+audience\s+NOT NULL", sql) is not None)
    check("migration: schedule XOR post constraint", "content_item_schedule_xor_post" in sql)
    check("migration: crew_agent revoked on canon", "REVOKE INSERT, UPDATE, DELETE, TRUNCATE" in sql)


def main() -> int:
    print("Stream A — offline acceptance\n")
    print("fixtures (§7):");        test_fixtures_shape()
    print("naming, fail closed:");  test_naming_fail_closed()
    print("drive rights:");         test_drive_rights()
    print("claim seeding:");        test_claim_seeding()
    print("schedule xor post:");    test_schedule_xor_post()
    print("migration is §7:");      test_migration_is_section_7()
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
