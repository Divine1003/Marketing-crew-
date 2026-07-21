"""surfaces/friday.py — the Friday freeze and notification (Stream I).

The pack freezes at 17:30 and the Telegram notification goes at 18:00, every Friday. A fixed arrival
turns review into a habit, not an interruption, so the pack NEVER waits: anything not cleared by the
freeze ships inside the pack marked not-ready, with the reason. A late pack is worse than a short one.

The notification carries the count, how many are flagged, the second-approver load, and whether anyone
is on rota this weekend. A weekend with nobody on it fails loudly, in plain words.
"""
from __future__ import annotations

from datetime import datetime, time

FREEZE = time(17, 30)
NOTIFY = time(18, 0)
# a row is "ready" if it has cleared Guardian / been approved; anything else ships marked not-ready.
READY_STATES = {"cleared", "approved", "awaiting_second", "scheduled"}


def freeze_pack(ledger, item_ids: list[str], *, now: datetime) -> dict:
    """Freeze the pack. Unfinished items are marked not-ready but STILL ship (the pack never waits)."""
    rows = []
    for cid in item_ids:
        it = ledger._require(cid)
        ready = it.get("state") in READY_STATES
        if not ready:
            it["not_ready"] = True
        rows.append({"id": cid, "state": it.get("state"), "not_ready": not ready})
    return {"frozen_at": now, "shipped": True, "rows": rows}


def friday_notification(pack: dict, *, flags: int = 0, second_approver_load: int = 0,
                        rota: list[str] | None = None) -> dict:
    rota = rota or []
    rows = pack["rows"]
    if rota:
        rota_message = "on rota this weekend: " + ", ".join(rota)
    else:
        rota_message = "nobody is on rota this weekend; the fast lane will not ping anyone"
    return {
        "count": len(rows),
        "not_ready": sum(1 for r in rows if r["not_ready"]),
        "flags": flags,
        "second_approver_load": second_approver_load,
        "rota": rota,
        "rota_empty": not rota,
        "rota_message": rota_message,
        "shipped_on_time": pack["shipped"],
    }
