"""crew/ledger_interface.py — the §7 ledger contract every agent signs (Stream B).

The interface the gate helpers (crew/gates.py) and agents read/write through. The real
Postgres-backed ledger and tests/fakes/fake_ledger.py both implement it. Reads are the canon the
gates enforce against; writes are the ledger work agents record.

The real DB implementation is PENDING Track 0 (no Postgres yet); everything proves itself against
the fake, exactly as Stream A did.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional, Protocol, runtime_checkable


@runtime_checkable
class LedgerRead(Protocol):
    # canon reads the gates depend on
    def get_product(self, product_id) -> Optional[dict]: ...
    def get_customer(self, customer_id) -> Optional[dict]: ...
    def get_customer_consent(self, customer_id) -> list[dict]: ...
    def get_customer_product(self, customer_id, product_id) -> Optional[dict]: ...
    def get_asset(self, asset_id) -> Optional[dict]: ...
    def lookup_claim(self, text: str) -> Optional[dict]:
        """RAW exact-text lookup in approved_claim (no active/period filter). is_approved_claim
        applies the policy — the ledger just fetches the row."""
        ...


@runtime_checkable
class LedgerWrite(Protocol):
    def create_content_item(self, *, kind=None, platform=None, audience=None, pillar=None,
                            copy=None, **fields) -> str: ...
    def record_scheduled(self, content_item_id, *, scheduled_for: datetime, by: str) -> None:
        """Human scheduled on our own page: set scheduled_for + state. Fails if already posted."""
        ...
    def record_posted(self, content_item_id, *, posted_url: str, by: str,
                      posted_at: Optional[datetime] = None) -> None:
        """Human posted a reply: set posted_url + state. Fails if already scheduled."""
        ...
    def attach_external_post_id(self, content_item_id, external_post_id: str) -> None: ...
    def add_review_feedback(self, content_item_id, *, scope: str, verdict: str,
                            reason: Optional[str] = None, slide_index: Optional[int] = None,
                            actor_handle: Optional[str] = None, drive_ref: Optional[str] = None) -> str: ...
    def sync_drive_file(self, *, drive_file_id, folder_class, **fields) -> str:
        """Sync one Drive file to the asset table; folder class maps to rights (unknown => unreachable)."""
        ...


@runtime_checkable
class Ledger(LedgerRead, LedgerWrite, Protocol):
    """The full ledger: canon reads + ledger writes."""
    ...
