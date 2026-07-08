#!/usr/bin/env python3
"""tests/test_surfaces.py — Stream E offline acceptance (no network, no DB).

Acceptance: approving/killing a row writes a content_event + updates
content_item.status; killed rows retained with reason; scheduled rows carry
scheduled_for. Plus runbook build (1 block per row, link-placement instruction)
and the pack-ready ping. The fake ledger mirrors the real transition contracts.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("surfaces", "surfaces/pack_index", "crew", "db"):
    sys.path.insert(0, str(ROOT / sub))

import build as runbook            # noqa: E402  surfaces/pack_index/build.py
import notify as notify_mod        # noqa: E402  surfaces/notify.py
import review as review_mod        # noqa: E402  surfaces/pack_index/review.py
from review import Decision        # noqa: E402

PASS = FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print(f"  ok    {name}")
    else:
        FAIL += 1; print(f"  FAIL  {name}  {detail}")


# ── fake ledger mirroring the real transition contracts ──────────────────────
_VERDICT_STATUS = {"approve": "approved", "edit": "approved", "kill": "killed"}
_VERDICT_EVENT = {"approve": "approved", "edit": "edited", "kill": "killed"}


class FakeLedger:
    def __init__(self, ids):
        self.items = {i: {"status": "drafted", "kill_reason": None,
                          "scheduled_for": None, "was_edited": False,
                          "external_post_id": None} for i in ids}
        self.events = []     # (item_id, event_type, actor)

    def _ev(self, item_id, etype, actor):
        self.events.append((item_id, etype, actor))

    def submit_for_review(self, item_id, actor="agent"):
        self.items[item_id]["status"] = "awaiting_review"
        self._ev(item_id, "awaiting_review", actor)

    def review(self, item_id, verdict, reviewed_by, edited=False, kill_reason=None):
        it = self.items[item_id]
        it["status"] = _VERDICT_STATUS[verdict]
        it["was_edited"] = edited or verdict == "edit"
        it["kill_reason"] = kill_reason
        self._ev(item_id, _VERDICT_EVENT[verdict], reviewed_by)

    def schedule(self, item_id, when, actor="human", actor_id=None):
        self.items[item_id]["status"] = "scheduled"
        self.items[item_id]["scheduled_for"] = when
        self._ev(item_id, "scheduled", actor)

    def mark_posted(self, item_id, external_post_id=None, actor="human", actor_id=None):
        self.items[item_id]["status"] = "posted"
        self.items[item_id]["external_post_id"] = external_post_id
        self._ev(item_id, "posted", actor)


def events_for(led, item_id):
    return [e[1] for e in led.events if e[0] == item_id]


# ── decision round-trip (the acceptance) ─────────────────────────────────────
def test_submit_and_approve():
    led = FakeLedger(["a", "b", "c", "d"])
    review_mod.submit_pack_for_review(led, list(led.items))
    check("submit: all drafts move to awaiting_review",
          all(v["status"] == "awaiting_review" for v in led.items.values()))
    check("submit: awaiting_review event logged per item",
          all("awaiting_review" in events_for(led, i) for i in led.items))

    status = review_mod.apply_decision(led, "a", Decision(action="approve", reviewed_by="tobi"))
    check("approve: status -> approved", status == "approved" and led.items["a"]["status"] == "approved")
    check("approve: writes content_event", "approved" in events_for(led, "a"))


def test_kill_retains_reason():
    led = FakeLedger(["a"])
    review_mod.submit_pack_for_review(led, ["a"])
    review_mod.apply_decision(led, "a", Decision(action="kill", reviewed_by="tobi",
                                                 kill_reason="off-voice; clinical claim"))
    check("kill: status -> killed", led.items["a"]["status"] == "killed")
    check("kill: reason retained on the row", led.items["a"]["kill_reason"] == "off-voice; clinical claim")
    check("kill: killed event logged", "killed" in events_for(led, "a"))

    led2 = FakeLedger(["b"])
    try:
        review_mod.apply_decision(led2, "b", Decision(action="kill", reviewed_by="x"))
        ok = False
    except ValueError:
        ok = True
    check("kill: refuses without a reason", ok)


def test_schedule_carries_when():
    led = FakeLedger(["a"])
    review_mod.submit_pack_for_review(led, ["a"])
    review_mod.apply_decision(led, "a", Decision(action="approve", reviewed_by="ada"))
    review_mod.apply_decision(led, "a", Decision(action="schedule", reviewed_by="ada",
                                                 scheduled_for="2026-07-03T09:00+01:00"))
    check("schedule: status -> scheduled", led.items["a"]["status"] == "scheduled")
    check("schedule: scheduled_for carried", led.items["a"]["scheduled_for"] == "2026-07-03T09:00+01:00")
    check("schedule: scheduled event logged", "scheduled" in events_for(led, "a"))
    try:
        review_mod.apply_decision(led, "a", Decision(action="schedule", reviewed_by="ada"))
        ok = False
    except ValueError:
        ok = True
    check("schedule: refuses without scheduled_for", ok)


# ── runbook surface ──────────────────────────────────────────────────────────
def sample_rows():
    return [
        {"order": 2, "platform": "x", "destination": "@PluralHealth", "recommended_time": "2026-07-03T09:00",
         "caption": "Clinics going offline-first.", "media_filename": "02_x_x_landscape_1600x900.png",
         "media_spec": "x_landscape_1600x900", "link_placement": "first_comment",
         "link_url": "https://plural.health/neoehr", "status": "awaiting_review", "content_item_id": "ci-2"},
        {"order": 1, "platform": "linkedin", "destination": "Plural Health", "recommended_time": "2026-07-02T08:00",
         "caption": "How small clinics cut record errors.", "media_filename": "01_linkedin_li_square_1200x1200.png",
         "media_spec": "li_square_1200x1200", "link_placement": "first_comment",
         "link_url": "https://plural.health/neoehr", "status": "approved", "content_item_id": "ci-1"},
    ]


def test_runbook_build():
    with tempfile.TemporaryDirectory() as d:
        res = runbook.build_runbook(sample_rows(), pack_label="2026-W27", out_dir=d)
        doc = Path(res["path"]).read_text()
        check("runbook: one card per row", doc.count('class="card"') == 2, str(doc.count('class="card"')))
        check("runbook: ordered (LinkedIn #1 before X #2)",
              doc.index(">#1<") < doc.index(">#2<"))
        check("runbook: first-comment link instruction present",
              "add this as the FIRST comment" in doc)
        check("runbook: summary counts surfaced",
              res["total"] == 2 and res["awaiting_review"] == 1, str(res))
        check("runbook: machine index emitted", (Path(d) / "runbook-index.json").exists())


def test_link_instruction():
    check("link: body", "in the caption body" in runbook.link_instruction("body", "u"))
    check("link: bio", "page bio" in runbook.link_instruction("bio", "u"))
    check("link: none", runbook.link_instruction("none", None) == "No link for this post.")


# ── pack-ready ping ──────────────────────────────────────────────────────────
def test_notify():
    n = notify_mod.ConsoleNotifier()
    summary = notify_mod.PackSummary(total=5, awaiting_review=4,
                                     by_platform={"linkedin": 3, "x": 2},
                                     runbook_path="/tmp/runbook.html",
                                     pack_label="2026-W27", review_by="Mon 12:00 WAT")
    subject, body = notify_mod.notify_pack_ready(n, summary)
    check("notify: message dispatched", len(n.sent) == 1)
    check("notify: awaiting-review count in body", "4 awaiting" in body)
    check("notify: SLA + runbook included", "SLA" in body and "/tmp/runbook.html" in body)


def main() -> int:
    print("Stream E — surfaces offline acceptance\n")
    print("decision round-trip:"); test_submit_and_approve(); test_kill_retains_reason(); test_schedule_carries_when()
    print("runbook:"); test_runbook_build(); test_link_instruction()
    print("notify:"); test_notify()
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
