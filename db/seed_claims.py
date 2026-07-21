"""db/seed_claims.py — seed the approved_claim table from canon/approved_claims.md (Stream A).

The markdown was always a stopgap (plan §3: claims are structured canon, they live in the DB and
are edited in the console). Stream A parses the PC / WC / CC rows out of it into approved_claim
rows. **Every seeded row lands `active = false`** — the file's own header says "nothing in this
file is approved yet", and the plan's rule is that agents propose and an admin approves. So the
seed populates proposals, not approvals; Guardian keeps blocking every claim until a human flips
`active` in the console. That is the correct, fail-closed default.

id prefix -> claim type:  PC = platform, WC = world.  CC rows are CUSTOMER claims: they are not
approved_claim rows at all (naming a customer is governed by customer + customer_consent), so they
are returned separately for a human to wire up, never silently dropped.

Pure text parsing, offline.
"""
from __future__ import annotations

import re
from pathlib import Path

_ROW = re.compile(r"^\|\s*(PC|WC|CC)-(\d+)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*$")
_TYPE = {"PC": "platform", "WC": "world"}


def parse_approved_claims(md_path: str | Path) -> dict:
    """Return {'claims': [...platform/world rows...], 'customer_claims': [...CC rows...]}.
    Each claim: {id, text, type, active(False), recommended_status, note}."""
    claims, customer_claims = [], []
    for line in Path(md_path).read_text(encoding="utf-8").splitlines():
        m = _ROW.match(line)
        if not m:
            continue
        prefix, num, text, status, note = m.groups()
        if text.lower() == "claim":            # header row
            continue
        cid = f"{prefix}-{num}"
        row = {"id": cid, "text": text,
               "recommended_status": _clean(status), "note": note,
               "active": False, "approved_by": None, "approved_at": None}
        if prefix in _TYPE:
            row["type"] = _TYPE[prefix]
            claims.append(row)
        else:                                   # CC — a customer claim, not an approved_claim
            customer_claims.append(row)
    return {"claims": claims, "customer_claims": customer_claims}


def _clean(s: str) -> str:
    return re.sub(r"\*+", "", s).strip().lower()      # drop ** bold markers
