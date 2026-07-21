"""tests/fakes/fake_ledger.py — in-memory ledger in the plan §7 shape (Stream A). No database.

Named fake_ledger (not ledger) to avoid colliding with crew/ledger.py when several suites share a
process under tests/run_all.py.

Canon reads over the fixtures, ledger writes into memory, Drive sync mapping folder class to
rights, and claim seeding from the markdown. Every stream builds against this while Track 0's real
Postgres is unprovisioned.

The fail-closed *behaviour* checks here (may_name, asset_reachable) are the behaviour Stream B's
crew/gates.py will enforce against the real DB. They live on the fake so Stream A can prove its
"done when" offline.
"""
from __future__ import annotations

import os
import sys
from datetime import date, datetime
from typing import Optional

_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.normpath(os.path.join(_HERE, "..", "fixtures")),
           os.path.normpath(os.path.join(_HERE, "..", "..", "db")),
           os.path.normpath(os.path.join(_HERE, "..", "..", "crew"))):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from drive_rights import folder_class_to_rights                       # db/drive_rights.py
from seed_claims import parse_approved_claims                          # db/seed_claims.py
import gates                                                           # crew/gates.py (single source of gate logic)


def _default_fixtures() -> dict:
    import fixtures  # tests/fixtures/fixtures.py
    return fixtures.load()


def _as_date(v):
    return date.fromisoformat(v) if isinstance(v, str) else v


class FakeLedger:
    def __init__(self, fixtures: Optional[dict] = None):
        data = fixtures if fixtures is not None else _default_fixtures()
        self.product = data.get("product", [])
        self.customer = data.get("customer", [])
        self.customer_consent = data.get("customer_consent", [])
        self.customer_product = data.get("customer_product", [])
        self.approved_claim = list(data.get("approved_claim", []))
        self.approver = data.get("approver", [])
        self.target = list(data.get("target", []))          # audience segments / metric goals (canon)
        # assets: rights come from folder class unless explicitly set (e.g. 'generated')
        self.asset = []
        for a in data.get("asset", []):
            a = dict(a)
            a.setdefault("rights", folder_class_to_rights(a.get("folder_class")))
            self.asset.append(a)
        # ledger (append-only)
        self.content_item: dict[str, dict] = {}
        self.content_media: list[dict] = []
        self.review_feedback: list[dict] = []
        self.suggestion: list[dict] = []
        self.scan_item: list[dict] = []          # Stream D / Scout (added by migration 0002)
        self.lead: list[dict] = []
        # console (Stream C): people/auth, the canon-proposal inbox, an audit trail
        self.person: list[dict] = []
        self.magic_link: dict[str, dict] = {}
        self.canon_proposal: list[dict] = []
        self.audit: list[dict] = []
        self.counters: dict[str, int] = {}       # Stream I (expiries, four failure counters)
        self.performance_snapshot: list[dict] = []  # Stream K (migration 0003)
        self.metric_rollup: list[dict] = []         # Stream K (migration 0003)
        self.proposal: list[dict] = []              # Stream L (Analyst); K reads it for one counter
        self._seq = 0

    def _id(self, p="gen"):
        self._seq += 1
        return f"{p}-{self._seq}"

    @staticmethod
    def _find(rows, **kw):
        return next((r for r in rows if all(r.get(k) == v for k, v in kw.items())), None)

    # ── canon reads ──────────────────────────────────────────────────────────
    def get_product(self, product_id): return self._find(self.product, id=product_id)
    def get_customer(self, customer_id): return self._find(self.customer, id=customer_id)
    def get_customer_consent(self, customer_id):
        return [c for c in self.customer_consent if c.get("customer_id") == customer_id]
    def consent_for(self, customer_id, scope):
        return self._find(self.customer_consent, customer_id=customer_id, scope=scope)
    def get_customer_product(self, customer_id, product_id):
        return self._find(self.customer_product, customer_id=customer_id, product_id=product_id)
    def get_asset(self, asset_id): return self._find(self.asset, id=asset_id)
    def get_approvers(self, role=None):
        return [a for a in self.approver if role is None or a.get("role") == role]

    def lookup_claim(self, text):
        """Raw exact-text lookup (no active/period filter). gates.is_approved_claim applies policy."""
        return self._find(self.approved_claim, text=text)

    def find_approved_claim(self, text, *, on: Optional[date] = None):
        """Convenience: the raw row IF crew/gates.py approves it, else None."""
        d = gates.is_approved_claim(self, text, on or date.today())
        return self.lookup_claim(text) if d.allowed else None

    # ── convenience guards: delegate to crew/gates.py (the single source of gate logic) ──
    def may_name(self, customer_id, on: date) -> bool:
        return gates.may_name_customer(self, customer_id, on).allowed

    def may_name_for_product(self, customer_id, product_id, on: date) -> bool:
        return gates.may_name_customer_for_product(self, customer_id, product_id, on).allowed

    def may_use_asset(self, asset_id) -> bool:
        return gates.may_use_asset(self, asset_id).allowed

    # ── Drive sync ───────────────────────────────────────────────────────────
    def sync_drive_file(self, *, drive_file_id, folder_class, uri=None, type="image",
                        people_visible=False, release_on_file=False) -> str:
        """Sync one Drive file into the asset table. Folder class maps to rights; a file outside a
        known folder lands 'unknown' and is unreachable."""
        aid = self._id("asset")
        self.asset.append({"id": aid, "drive_file_id": drive_file_id, "uri": uri, "type": type,
                           "folder_class": folder_class, "rights": folder_class_to_rights(folder_class),
                           "people_visible": people_visible, "release_on_file": release_on_file,
                           "expiry": None, "tags": None, "indexed_at": "now"})
        return aid

    # ── claim seeding from the markdown (all land active=false) ────────────────
    def seed_approved_claims(self, md_path) -> dict:
        parsed = parse_approved_claims(md_path)
        for c in parsed["claims"]:
            self.approved_claim.append({**c, "period_start": None, "period_end": None,
                                        "product_id": None, "superseded_by": None})
        return parsed

    # ── ledger writes ──────────────────────────────────────────────────────────
    def create_content_item(self, *, kind=None, platform=None, audience=None, pillar=None,
                            copy=None, **fields) -> str:
        cid = self._id("ci")
        row = {"id": cid, "kind": kind, "platform": platform, "audience": audience, "pillar": pillar,
               "copy": copy, "state": "drafted", "gate_state": None,
               "scheduled_for": None, "posted_url": None, "external_post_id": None, "posted_at": None,
               "link_pending": False, "resolve_attempts": 0, "revision_count": 0, "evergreen": False,
               "second_approver_required": False}
        row.update(fields)
        self.content_item[cid] = row
        return cid

    def record_scheduled(self, cid, *, scheduled_for: datetime, by: str) -> None:
        it = self._require(cid)
        if it["posted_url"] is not None:
            raise ValueError("already posted; an item is scheduled OR posted, never both")
        it.update(scheduled_for=scheduled_for, approver_handle=by, state="awaiting_post")

    def record_posted(self, cid, *, posted_url: str, by: str, posted_at=None) -> None:
        it = self._require(cid)
        if it["scheduled_for"] is not None:
            raise ValueError("already scheduled; an item is scheduled OR posted, never both")
        it.update(posted_url=posted_url, approver_handle=by, posted_at=posted_at, state="posted")

    def attach_external_post_id(self, cid, external_post_id: str) -> None:
        self._require(cid)["external_post_id"] = external_post_id

    def log_scan_item(self, *, source, raw, gate_state, drop_reason=None, no_go_hit=None,
                      source_url=None, relevance=None, risk=None, half_life_hours=None,
                      classified_as=None) -> str:
        """Scout logs every gated item. A block must carry a drop_reason (schema CHECK)."""
        if gate_state == "block" and not drop_reason:
            raise ValueError("a blocked scan_item must carry a drop_reason")
        sid = self._id("scan")
        self.scan_item.append({"id": sid, "source": source, "source_url": source_url, "raw": raw,
                               "gate_state": gate_state, "drop_reason": drop_reason, "no_go_hit": no_go_hit,
                               "relevance": relevance, "risk": risk, "half_life_hours": half_life_hours,
                               "classified_as": classified_as})
        return sid

    def add_suggestion(self, **row) -> str:
        sid = self._id("sugg")
        self.suggestion.append({"id": sid, "status": "proposed", **row})
        return sid

    def add_research_brief(self, **row) -> str:
        bid = self._id("brief")
        if not hasattr(self, "research_brief"):
            self.research_brief = []
        self.research_brief.append({"id": bid, **row})
        return bid

    def add_review_feedback(self, cid, *, scope, verdict, reason=None, slide_index=None,
                            actor_handle=None, drive_ref=None) -> str:
        fid = self._id("rf")
        self.review_feedback.append({"id": fid, "content_item_id": cid, "scope": scope,
                                     "slide_index": slide_index, "verdict": verdict, "reason": reason,
                                     "actor_handle": actor_handle, "drive_ref": drive_ref, "at": "now"})
        return fid

    # ── console storage (Stream C): people, magic links, canon writes, proposals, audit ──
    # These are dumb stores. Role enforcement ("only an admin writes canon") lives in the
    # console/ services (app layer) and, in production, in the DB grant (see 0001_init.sql).
    def add_person(self, *, email, telegram=None, role) -> str:
        pid = self._id("person")
        self.person.append({"id": pid, "email": email, "telegram": telegram, "role": role, "active": True})
        return pid

    def get_person(self, person_id): return self._find(self.person, id=person_id)
    def get_person_by_email(self, email): return self._find(self.person, email=email)

    def store_magic_link(self, *, token, person_id, expires_at) -> None:
        self.magic_link[token] = {"person_id": person_id, "expires_at": expires_at, "used": False}

    def get_magic_link(self, token): return self.magic_link.get(token)
    def mark_magic_link_used(self, token):
        if token in self.magic_link:
            self.magic_link[token]["used"] = True

    # canon writers (the console calls these as admin; agents never reach them)
    def add_customer(self, **row) -> str:
        cid = row.get("id") or self._id("cust")
        self.customer.append({"id": cid, "state": "prospect", "may_name": False,
                              "may_describe_unnamed": False, **row})
        return cid

    def update_customer(self, customer_id, **changes) -> None:
        c = self.get_customer(customer_id)
        if c is None:
            raise KeyError(f"unknown customer {customer_id}")
        c.update(changes)

    def upsert_product(self, **row) -> str:
        existing = self.get_product(row.get("id")) if row.get("id") else None
        if existing:
            existing.update(row); return existing["id"]
        pid = row.get("id") or self._id("prod")
        self.product.append({"id": pid, "may_mention": False, **row})
        return pid

    def add_approved_claim(self, **row) -> str:
        cid = row.get("id") or self._id("claim")
        self.approved_claim.append({"id": cid, "active": False, **row})
        return cid

    def add_campaign(self, **row) -> str:
        cid = row.get("id") or self._id("camp")
        self.campaign = getattr(self, "campaign", [])
        self.campaign.append({"id": cid, "active": True, **row})
        return cid

    def add_calendar_event(self, **row) -> str:
        cid = row.get("id") or self._id("cal")
        self.calendar_event = getattr(self, "calendar_event", [])
        self.calendar_event.append({"id": cid, "default_gate": "flag", **row})
        return cid

    # canon-proposal inbox
    def add_canon_proposal(self, **row) -> str:
        pid = self._id("prop")
        self.canon_proposal.append({"id": pid, "status": "pending", **row})
        return pid

    def get_canon_proposal(self, proposal_id): return self._find(self.canon_proposal, id=proposal_id)
    def list_canon_proposals(self, status=None):
        return [p for p in self.canon_proposal if status is None or p.get("status") == status]

    def resolve_canon_proposal(self, proposal_id, *, status, reviewed_by=None) -> None:
        p = self.get_canon_proposal(proposal_id)
        if p is None:
            raise KeyError(f"unknown proposal {proposal_id}")
        p.update(status=status, reviewed_by=reviewed_by, reviewed_at="now")

    def add_audit(self, **row) -> str:
        aid = self._id("audit")
        self.audit.append({"id": aid, **row})
        return aid

    # ── analytics (Stream K): idempotent upserts keyed so a re-run is a no-op ──
    def upsert_snapshot(self, *, content_item_id, captured_at, metric, value, platform=None) -> str:
        key = (content_item_id, captured_at, metric)
        for s in self.performance_snapshot:
            if (s["content_item_id"], s["captured_at"], s["metric"]) == key:
                s["value"] = value; return s["id"]
        sid = self._id("snap")
        self.performance_snapshot.append({"id": sid, "content_item_id": content_item_id,
                                          "captured_at": captured_at, "metric": metric,
                                          "value": value, "platform": platform})
        return sid

    def upsert_rollup(self, *, period, audience, metric, value) -> str:
        key = (period, audience, metric)
        for r in self.metric_rollup:
            if (r["period"], r["audience"], r["metric"]) == key:
                r["value"] = value; return r["id"]
        rid = self._id("rollup")
        self.metric_rollup.append({"id": rid, "period": period, "audience": audience,
                                   "metric": metric, "value": value})
        return rid

    def add_proposal(self, **row) -> str:
        pid = self._id("proposal")
        self.proposal.append({"id": pid, "status": "proposed", "applied_at": None, **row})
        return pid

    # ── console/surfaces state helpers (Stream I) ──────────────────────────────
    def set_item_state(self, cid, state) -> None:
        self._require(cid)["state"] = state

    def record_approval(self, cid, *, by, role) -> None:
        self._require(cid).setdefault("approvals", []).append({"by": by, "role": role})

    def approvals_for(self, cid) -> list[dict]:
        return self._require(cid).get("approvals", [])

    def bump_counter(self, name: str, n: int = 1) -> int:
        self.counters[name] = self.counters.get(name, 0) + n
        return self.counters[name]

    def _require(self, cid) -> dict:
        it = self.content_item.get(cid)
        if it is None:
            raise KeyError(f"unknown content_item {cid}")
        return it
