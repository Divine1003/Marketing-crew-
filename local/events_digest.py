"""local/events_digest.py — LOCAL-RUN SCAFFOLDING ONLY. Not the real architecture.

In the real build, Scout owns the event digest and it rides in the Friday pack, SEPARATE from the
Researcher's weekly brief (see the plan / researcher.md / scout.md). This module exists only so the
LOCAL test PDF can show one document with everything in it — a testing convenience, nothing more.

It does NOT change that ownership and touches no agent prompt. It just runs Scout's REAL gate/sort
logic (crew/scout.run_item with bucket='events') over a few demo event signals, so the events shown
in the local PDF genuinely passed through Scout. Do not mistake this merge for the real design.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("crew", "scanner"):
    p = str(ROOT / sub)
    if p not in sys.path:
        sys.path.insert(0, p)

import scout as scout_mod          # crew/scout.py
from no_go import NoGoScreen       # scanner

DEMO_COMPETITORS = ["Rival Health", "Acme Clinical"]

# Demo event signals. `action` is the speak/attend/exhibit call; the rest is what a digest carries.
DEMO_EVENTS = [
    {"action": "speak", "name": "Nigeria Health Innovation Summit", "date": "12 Aug 2026",
     "location": "Lagos",
     "why": "the resilience track fits our offline-first angle, and a speaker slot is still open",
     "text": "Nigeria Health Innovation Summit opens a call for speakers on clinic resilience."},
    {"action": "attend", "name": "PharmaConnect West Africa", "date": "20 Aug 2026",
     "location": "Abuja",
     "why": "pharmacy buyers from three states we do not cover yet will be in the room",
     "text": "PharmaConnect West Africa gathers pharmacy buyers from across the region."},
    {"action": "exhibit", "name": "Digital Health Expo Lagos", "date": "5 Sep 2026",
     "location": "Lagos",
     "why": "clinics evaluate EHR vendors at booth stage here; a stand earns its keep",
     "text": "Digital Health Expo Lagos hosts clinics comparing EHR vendors at booths."},
]


def scout_event_digest(now: datetime | None = None) -> list[dict]:
    """Run each demo event through Scout's real gate/sort and return the structured digest."""
    now = now or datetime(2026, 7, 16, 12, 0)
    screen = NoGoScreen.load(competitors=DEMO_COMPETITORS)
    digest = []
    for e in DEMO_EVENTS:
        item = scout_mod.ScoutItem(text=e["text"], bucket="events", audience="trade",
                                   pillar="company", why_now=e["date"])
        res = scout_mod.run_item(item, screen=screen, now=now, competitors=DEMO_COMPETITORS)
        digest.append({**e, "gate_state": res.gate_state, "sort": res.sort, "surfaced": res.surfaced})
    return digest
