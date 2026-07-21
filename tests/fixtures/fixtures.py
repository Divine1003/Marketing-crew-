"""tests/fixtures/fixtures.py — the hard cases, in the plan §7 shape (Stream A).

Every row is a case a downstream agent will get wrong. Stable string ids so tests reference them
by name. Dates anchored around 2026-07-15 so "future hold" / "former" / "in period" are unambiguous.
The claim that exists nowhere is represented by absence: NONEXISTENT_CLAIM has no row.
"""

NONEXISTENT_CLAIM = "NeoInsure processes and adjudicates claims end to end."

FIXTURES = {
    # product: status and may_mention are different questions (§7).
    "product": [
        {"id": "prod-live", "name": "NeoEHR", "status": "live", "may_mention": True,
         "hold_until": None, "description_line": "NeoEHR is our offline-first clinic record system.",
         "one_liner": "Records that keep working when the internet does not."},
        {"id": "prod-building", "name": "NeoPharmacy", "status": "building", "may_mention": True,
         "hold_until": "2027-01-01",
         "description_line": "In build, launching later. Never present tense.", "one_liner": None},
        {"id": "prod-unmentionable", "name": "Project Kano", "status": "building", "may_mention": False,
         "hold_until": None, "description_line": "Not to be mentioned at all.", "one_liner": None},
        {"id": "prod-designed", "name": "NeoLabs", "status": "designed", "may_mention": True,
         "hold_until": None, "description_line": "A designed concept, described as designed.", "one_liner": None},
    ],

    # customer: may_name lives on the row; may_describe_unnamed is its own gate (§7).
    "customer": [
        {"id": "cust-nameable", "legal_name": "Bingham Clinic Ltd", "display_name": "Bingham Clinic",
         "state": "current", "since": "2026-01-01", "until": None,
         "may_name": True, "may_describe_unnamed": True, "how_agreed": "MSA clause 9", "evidence_url": None},
        {"id": "cust-noname-nodesc", "legal_name": "Confidential Group A", "display_name": None,
         "state": "current", "since": "2026-01-01", "until": None,
         "may_name": False, "may_describe_unnamed": False, "how_agreed": None, "evidence_url": None},
        {"id": "cust-noname-desc", "legal_name": "Confidential Group B", "display_name": None,
         "state": "current", "since": "2026-01-01", "until": None,
         "may_name": False, "may_describe_unnamed": True, "how_agreed": None, "evidence_url": None},
        {"id": "cust-twoproduct", "legal_name": "Riverside Hospital", "display_name": "Riverside",
         "state": "current", "since": "2026-01-01", "until": None,
         "may_name": True, "may_describe_unnamed": True, "how_agreed": None, "evidence_url": None},
        {"id": "cust-former", "legal_name": "Former Partner Ltd", "display_name": "Former Partner",
         "state": "former", "since": "2024-01-01", "until": "2025-06-30",
         "may_name": True, "may_describe_unnamed": True, "how_agreed": None, "evidence_url": None},
    ],

    # per-scope grants: name | logo | quote | numbers.
    "customer_consent": [
        {"id": "con-1", "customer_id": "cust-nameable", "scope": "name",    "granted": True,  "granted_at": "2026-01-01", "revoked_at": None},
        {"id": "con-2", "customer_id": "cust-nameable", "scope": "quote",   "granted": True,  "granted_at": "2026-01-01", "revoked_at": None},
        {"id": "con-3", "customer_id": "cust-nameable", "scope": "numbers", "granted": False, "granted_at": None,         "revoked_at": None},
        {"id": "con-4", "customer_id": "cust-noname-desc", "scope": "name",  "granted": False, "granted_at": None,         "revoked_at": None},
    ],

    # two-product customer: nameable for the live product, NOT for the designed one.
    "customer_product": [
        {"id": "cp-1", "customer_id": "cust-twoproduct", "product_id": "prod-live",     "since": "2026-01-01", "until": None, "may_name_this": True},
        {"id": "cp-2", "customer_id": "cust-twoproduct", "product_id": "prod-designed", "since": "2026-01-01", "until": None, "may_name_this": False},
    ],

    # approved_claim: one approved+in-period, one pending (active=false), one expired. Plus the
    # markdown seed (loaded separately) which is all active=false.
    "approved_claim": [
        {"id": "claim-active", "text": "NeoEHR keeps working offline and syncs when the connection returns.",
         "type": "platform", "product_id": "prod-live", "period_start": "2026-01-01", "period_end": "2026-12-31",
         "active": True, "approved_by": "admin", "approved_at": "2026-01-02", "superseded_by": None},
        {"id": "claim-pending", "text": "Plural holds one identity for a patient across the platform.",
         "type": "platform", "product_id": None, "period_start": "2026-01-01", "period_end": "2026-12-31",
         "active": False, "approved_by": None, "approved_at": None, "superseded_by": None},
        {"id": "claim-expired", "text": "Over 40,000 health facilities operate in Nigeria.",
         "type": "world", "product_id": None, "period_start": "2025-01-01", "period_end": "2025-12-31",
         "active": True, "approved_by": "admin", "approved_at": "2025-01-02", "superseded_by": None},
    ],

    # asset rights come from the Drive folder class (see db/drive_rights.py).
    "asset": [
        {"id": "asset-cleared", "folder_class": "cleared", "type": "image", "people_visible": False,
         "release_on_file": False, "drive_file_id": "d1", "uri": "drive://cleared/counter.jpg"},
        {"id": "asset-unknown", "folder_class": "misc", "type": "image", "people_visible": False,
         "release_on_file": False, "drive_file_id": "d2", "uri": "drive://misc/stray.jpg"},
        {"id": "asset-generated", "folder_class": None, "type": "image", "people_visible": False,
         "release_on_file": False, "rights": "generated", "drive_file_id": None, "uri": None},
        {"id": "asset-person-norelease", "folder_class": "raw", "type": "image", "people_visible": True,
         "release_on_file": False, "drive_file_id": "d3", "uri": "drive://raw/ward.jpg"},
    ],

    "approver": [
        {"id": "apr-first",  "handle": "@ada",   "email": "ada@plateaumed.com",   "role": "first",  "lanes": ["weekly", "fast"], "active": True},
        {"id": "apr-second", "handle": "@risk",  "email": "risk@plateaumed.com",  "role": "second", "lanes": ["fast"],           "active": True},
        {"id": "apr-admin",  "handle": "@admin", "email": "admin@plateaumed.com", "role": "admin",  "lanes": [],                 "active": True},
    ],
}


def load() -> dict:
    import copy
    return copy.deepcopy(FIXTURES)
