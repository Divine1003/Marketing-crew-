"""db/drive_rights.py — Drive folder class -> asset rights (Stream A).

Drive sync reads which folder a file sits in and maps it to rights. The three known folders are
`cleared`, `needs-release` and `raw`. Anything OUTSIDE a known folder is `unknown`, and an asset
with unknown rights is unreachable. Fail closed: no folder, a stray folder, a typo -> unknown.

Pure and offline, so it is tested with no Drive and no database.
"""
from __future__ import annotations

# folder name (normalised) -> rights value stored on asset.rights
_KNOWN = {
    "cleared": "cleared",
    "needs-release": "needs_release",
    "needs_release": "needs_release",
    "raw": "raw",
}

# rights that may actually be published (see may_use_asset in crew/gates.py). Everything else,
# including 'unknown', 'needs_release' and 'raw', is unreachable.
USABLE_RIGHTS = {"cleared", "generated"}


def folder_class_to_rights(folder_class: str | None) -> str:
    """Map a Drive folder to rights. Unknown/absent folder -> 'unknown' (unreachable)."""
    if not folder_class:
        return "unknown"
    key = str(folder_class).strip().lower().replace(" ", "-")
    return _KNOWN.get(key, "unknown")


def asset_reachable(asset: dict) -> bool:
    """An asset is publishable only if its rights are usable AND (no person shown OR a release is
    on file). Anything else is unreachable. Fail closed on a missing field."""
    if asset.get("rights", "unknown") not in USABLE_RIGHTS:
        return False
    if asset.get("people_visible") and not asset.get("release_on_file"):
        return False
    return True
