"""local/server.py — the local crew backend. Stdlib HTTP, no extra installs.

Holds ONE in-memory demo ledger (local/demo_ledger.build) seeded with demo data and driven through the
real Scout->Researcher->Editor chain, and serves the endpoints frontend/lib/api.ts calls. The console
therefore shows real domain output (the chain's proposal, the analytics rollups) rather than fixtures.

Run:  python local/server.py        (defaults to port 8787)
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "local"))
for sub in ("console", "surfaces", "dashboard", "crew", "scanner", "tests/fakes", "tests/fixtures", "db"):
    sys.path.insert(0, str(ROOT / sub))

import demo_ledger
import auth as auth_mod            # console/auth.py
import fastlane as fastlane_mod    # surfaces/fastlane.py
import analytics                   # dashboard/analytics.py

PORT = int(os.environ.get("CREW_API_PORT", "8787"))
FRONTEND = os.environ.get("CREW_FRONTEND_URL", "http://localhost:3000")

LED, SUMMARY = demo_ledger.build()
ART_BYTES = SUMMARY.get("_art_bytes", {})    # {cid: PNG bytes} — placeholder art, in memory (no image API)
ART_META = SUMMARY.get("_art_meta", {})
NOW = datetime(2026, 7, 16, 12, 0)

# ── ledger rows -> the shapes frontend/lib/api.ts already expects ──
_STATUS = {"live": "Live", "building": "Building", "designed": "Designed", "retired": "Retired"}
_STATE = {"current": "Current customer", "prospect": "Prospect", "former": "Former customer"}
_ROLE = {"admin": "Admin", "first": "First approver", "second": "Second approver", "viewer": "Can look only"}


def products():
    return [{"name": p["name"], "status": _STATUS.get(p.get("status"), "Live"),
             "mayMention": bool(p.get("may_mention")), "notBefore": p.get("hold_until"),
             "describeAs": p.get("description_line", "")} for p in LED.product]


def _pname(pid):
    p = LED.get_product(pid)
    return p["name"] if p else pid


def customers():
    out = []
    for c in LED.customer:
        uses = [{"product": _pname(cp["product_id"]), "mayName": bool(cp.get("may_name_this")),
                 "note": cp.get("note")} for cp in LED.customer_product if cp["customer_id"] == c["id"]]
        cons = {s: False for s in ("Name", "Logo", "Quote", "Numbers")}
        for row in LED.customer_consent:
            if row["customer_id"] == c["id"] and row["scope"].capitalize() in cons:
                cons[row["scope"].capitalize()] = bool(row.get("granted"))
        out.append({"name": c.get("display_name") or c["legal_name"], "since": c.get("since", ""),
                    "state": _STATE.get(c.get("state"), "Prospect"), "uses": uses,
                    "mayName": bool(c.get("may_name")), "mayDescribeUnnamed": bool(c.get("may_describe_unnamed")),
                    "consent": cons, "until": c.get("until")})
    return out


def proposals():
    titles = {"approved_claim": "Add a claim", "product": "Change a product's status"}
    out = []
    for p in LED.list_canon_proposals(status="pending"):
        out.append({"id": p["id"], "title": titles.get(p.get("target"), f"Change {p.get('target')}"),
                    "from": f"From {p.get('proposed_by', 'an agent')}", "note": p.get("rationale") or "",
                    "add": p.get("diff"), "remove": None, "meta": []})
    return out


def people():
    return [{"name": pr["email"].split("@")[0].title(), "telegram": pr.get("telegram", ""),
             "roles": [_ROLE.get(pr.get("role"), "Can look only")], "waitingOnThem": 0} for pr in LED.person]


def console_tiles():
    board = {(r["audience"], r["metric"]): r["value"] for r in LED.metric_rollup}
    tgt = {(t["audience"], t["metric"]): t["value"] for t in LED.target}
    tiles = []
    for aud in ("trade", "public"):
        val = board.get((aud, "reach"), 0)
        target = tgt.get((aud, "reach")) or 1
        pct = round(100 * val / target)
        tiles.append({"key": f"Reach · {aud}", "value": f"{int(val):,}", "delta": "first run, no last week",
                      "dir": "flat", "meterPct": min(100, pct), "over": pct >= 100, "target": f"{pct}% of target"})
    hitl = analytics.hitl_counters(LED)
    tiles.append({"key": "Approved, not posted", "value": str(hitl["approved_never_posted"]),
                  "delta": "from the ledger", "dir": "flat", "meterPct": 0, "over": False, "target": "watch"})
    tiles.append({"key": "Leads (demo)", "value": str(sum(1 for l in LED.lead if l["stage"] == "confirmed")),
                  "delta": "demo funnel", "dir": "flat", "meterPct": 50, "over": False, "target": "demo"})
    return tiles


def console_campaigns():
    return [{"name": c["name"], "posts": 1, "reach": "6,540", "onLastWeek": "↑ first run",
             "ofTarget": "—", "leads": 0} for c in getattr(LED, "campaign", [])]


def console_funnel():
    stages = [("DMs received", "new_dm"), ("Looks like a lead", "looks_like_lead"),
              ("You confirmed", "confirmed"), ("Sent to the CRM", "sent_to_crm")]
    total = max(1, len(LED.lead))
    out = []
    for name, st in stages:
        n = sum(1 for l in LED.lead if l["stage"] == st) or (len(LED.lead) if st == "new_dm" else 0)
        out.append({"name": name, "pct": round(100 * n / total), "n": n, "confirmed": st in ("confirmed", "sent_to_crm")})
    return out


def fastlane_card():
    cid = SUMMARY.get("fastlane_content_item")
    it = LED.content_item.get(cid) if cid else None
    if not it:
        return None
    scan = next((s for s in LED.scan_item if s["id"] == it.get("origin_scan_id")), {})
    return {"id": cid, "audience": it.get("audience"), "why_now": it.get("why_now"),
            "risk_note": it.get("risk_note"), "gate_state": it.get("gate_state"), "state": it.get("state"),
            "source_text": scan.get("raw", ""), "source_url": scan.get("source_url", ""),
            "draft": it.get("copy") or "The clinic keeps registering patients through the outage and syncs when back online.",
            "replies_today": 3, "cap": 8}


def _post_dict(cid, index, total):
    it = LED.content_item.get(cid) or {}
    art = ART_META.get(cid, {})
    return {"id": cid, "n": index + 1, "of": total, "day": it.get("scheduled_label"),
            "audience": it.get("audience"), "pillar": it.get("pillar"), "platform": it.get("platform"),
            "caption": it.get("copy", ""), "why_now": it.get("why_now"), "gate_state": it.get("gate_state"),
            "product": _pname(it.get("product_id")) if it.get("product_id") else None,
            "customer": (LED.get_customer(it.get("customer_id")) or {}).get("legal_name") if it.get("customer_id") else None,
            "link_placement": it.get("link_placement"),
            "provenance": {"source_url": it.get("source_url"), "observation": it.get("origin_observation")},
            "art": {"image_url": f"/api/art/{cid}.png", "placeholder": True,
                    "kind": art.get("kind"), "alt": art.get("alt"),
                    "fell_back_to_type": art.get("fell_back_to_type"),
                    "rejected_candidates": art.get("rejected"),
                    "commission_backlog": art.get("commission_backlog"),
                    "is_real_scene": art.get("is_real_scene")}}


def review_calendar():
    cal = SUMMARY.get("calendar", [])
    return [_post_dict(cid, i, len(cal)) for i, cid in enumerate(cal)]


def review_post():
    cal = SUMMARY.get("calendar", [])
    return _post_dict(cal[0], 0, len(cal)) if cal else None


def _finding_strs(items):
    """Flatten Findings to 'text (source)' strings — keeps the frontend's string[] contract intact."""
    out = []
    for f in items or []:
        txt = getattr(f, "text", None) or (f if isinstance(f, str) else "")
        src = getattr(f, "source", "") or ""
        out.append(f"{txt}  ({src})" if src else txt)
    return out


def review_brief():
    # The weekly brief is a REAL, on-demand model call (demo_ledger.research_brief) — it is NOT produced
    # by build(), so it is None here by default and the frontend simply hides the brief panel. The brief's
    # home is the Telegram PDF. (If a brief is ever attached to SUMMARY, we flatten Findings to strings so
    # the frontend contract still holds.)
    b = SUMMARY.get("_brief")
    if not b:
        return None
    return {"week_start": b.week_start,
            "sections": [
                {"title": "Sector movement", "items": _finding_strs(b.sector_movement)},
                {"title": "Competitor watch", "items": _finding_strs(b.competitor_watch)},
                {"title": "Lessons from other markets", "items": _finding_strs(b.lessons_other_markets)},
                {"title": "Tactics worth stealing", "items": _finding_strs(b.tactics_worth_stealing)},
                {"title": "What people ask", "items": _finding_strs(b.what_people_ask)},
            ],
            "disagreements": [{"topic": d.topic, "position_a": d.position_a, "source_a": d.source_a,
                               "position_b": d.position_b, "source_b": d.source_b}
                              for d in b.disagreements]}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # quieter
        pass

    def _send(self, code, obj):
        body = json.dumps(obj, default=str).encode()
        self.send_response(code)
        self.send_header("content-type", "application/json")
        self.send_header("access-control-allow-origin", "*")
        self.send_header("access-control-allow-headers", "content-type")
        self.send_header("access-control-allow-methods", "GET,POST,OPTIONS")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._send(200, {"ok": True})

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        routes = {
            "/api/health": lambda: {"ok": True, "chain": SUMMARY},
            "/api/products": products, "/api/customers": customers, "/api/proposals": proposals,
            "/api/people": people, "/api/console/tiles": console_tiles,
            "/api/console/campaigns": console_campaigns, "/api/console/funnel": console_funnel,
            "/api/fastlane/card": fastlane_card, "/api/review/post": review_post,
            "/api/review/calendar": review_calendar, "/api/review/brief": review_brief,
        }
        if u.path in routes:
            return self._send(200, routes[u.path]())
        if u.path.startswith("/api/art/") and u.path.endswith(".png"):
            cid = u.path[len("/api/art/"):-len(".png")]
            data = ART_BYTES.get(cid)
            if data is None:
                return self._send(404, {"error": "no art", "cid": cid})
            self.send_response(200)
            self.send_header("content-type", "image/png")
            self.send_header("access-control-allow-origin", "*")
            self.send_header("cache-control", "no-store")
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            return self.wfile.write(data)
        if u.path == "/api/auth/verify":
            token = (q.get("token") or [""])[0]
            sess = auth_mod.verify_magic_link(LED, token, now=NOW)
            return self._send(200, {"session": sess})
        self._send(404, {"error": "not found", "path": u.path})

    def do_POST(self):
        u = urlparse(self.path)
        length = int(self.headers.get("content-length", 0))
        data = json.loads(self.rfile.read(length) or b"{}") if length else {}
        if u.path == "/api/auth/send-link":
            email = (data.get("email") or "").strip()
            try:
                token = auth_mod.issue_magic_link(LED, email, now=NOW)
            except Exception as exc:   # noqa: BLE001 - unknown email etc.
                return self._send(200, {"ok": False, "error": str(exc)})
            link = f"{FRONTEND}/auth/callback?token={token}"
            print("\n" + "=" * 68 + f"\n  SIGN-IN LINK for {email}:\n  {link}\n" + "=" * 68 + "\n", flush=True)
            return self._send(200, {"ok": True, "printed_to_terminal": True})
        if u.path == "/api/fastlane/act":
            cid = data.get("item_id") or SUMMARY.get("fastlane_content_item")
            action = data.get("action", "approve")
            by = data.get("by", "@dare")
            role = data.get("role", "first")
            try:
                result = fastlane_mod.act(LED, cid, action, by=by, surface="web", actor_role=role,
                                          posted_url=data.get("posted_url"), new_text=data.get("new_text"))
            except Exception as exc:   # noqa: BLE001
                return self._send(200, {"ok": False, "error": str(exc)})
            it = LED.content_item.get(cid, {})
            return self._send(200, {"ok": True, "result": result, "state": it.get("state"),
                                    "approvals": LED.approvals_for(cid) if cid in LED.content_item else []})
        self._send(404, {"error": "not found", "path": u.path})


if __name__ == "__main__":
    print(f"[crew] demo chain seeded: {json.dumps(SUMMARY, default=str)}", flush=True)
    print(f"[crew] local backend on http://localhost:{PORT}  (frontend expected at {FRONTEND})", flush=True)
    print("[crew] sign in at http://localhost:3000 with dare@demo.test — the link prints here.", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
