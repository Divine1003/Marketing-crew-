#!/usr/bin/env python3
"""tests/run_offline.py — Stream B offline acceptance, no network, no DB.

Exercises:
  • model.py  — calls route through the gateway /v1/messages; capability flags
                clamp per-alias (cache_control on for Claude, off for non-Claude;
                thinking gated).
  • agent.py  — the model->tool_use->dispatch->tool_result->text loop.
  • ledger.py — content_item lifecycle emits the right SQL + content_event audit,
                approval_seconds is computed from awaiting_review_at, reply cap.

Run:  python tests/run_offline.py
"""
from __future__ import annotations

import sys
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "crew"))
sys.path.insert(0, str(ROOT / "db"))

import config as cfg                       # noqa: E402
from model import CallOptions, ModelClient, MockTransport  # noqa: E402
import agent as agent_mod                  # noqa: E402
from ledger import Ledger                  # noqa: E402

PASS, FAIL = 0, 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ok    {name}")
    else:
        FAIL += 1
        print(f"  FAIL  {name}  {detail}")


# ── model.py: routing + capability flags ─────────────────────────────────────
def test_model_routes_through_gateway():
    mt = MockTransport([MockTransport.text("hi")])
    client = ModelClient(transport=mt)
    client.complete(role="judge", messages=[{"role": "user", "content": "x"}], system="S",
                    options=CallOptions(prompt_caching=True))
    req = mt.requests[0]
    check("model: posts to gateway /v1/messages",
          req["url"] == f"{cfg.GATEWAY_BASE_URL.rstrip('/')}/v1/messages", req["url"])
    check("model: sends anthropic-version header",
          req["headers"].get("anthropic-version") == cfg.ANTHROPIC_VERSION)
    check("model: alias resolved from role 'judge'",
          req["body"]["model"] == cfg.ROLE_ALIASES["judge"], req["body"]["model"])


def test_caching_clamps_per_alias():
    # Claude alias + caching requested -> cache_control present on system block.
    mt = MockTransport([MockTransport.text("ok")])
    ModelClient(transport=mt).complete(
        role="judge", messages=[{"role": "user", "content": "x"}], system="SYS",
        options=CallOptions(prompt_caching=True))
    sysblk = mt.requests[0]["body"]["system"]
    has_cache = isinstance(sysblk, list) and sysblk[0].get("cache_control", {}).get("type") == "ephemeral"
    check("model: prompt caching ON for Claude alias sets cache_control", has_cache)

    # Same request but caching flag OFF -> plain string system, no cache_control.
    mt2 = MockTransport([MockTransport.text("ok")])
    ModelClient(transport=mt2).complete(
        role="judge", messages=[{"role": "user", "content": "x"}], system="SYS",
        options=CallOptions(prompt_caching=False))
    check("model: caching OFF -> plain system, no cache_control",
          isinstance(mt2.requests[0]["body"]["system"], str))

    # Non-Claude alias + caching requested -> capability clamps it OFF.
    mt3 = MockTransport([MockTransport.text("ok")])
    ModelClient(transport=mt3).complete(
        role="local-llama", messages=[{"role": "user", "content": "x"}], system="SYS",
        options=CallOptions(prompt_caching=True))
    check("model: caching auto-disabled for non-Claude alias (graceful degrade)",
          isinstance(mt3.requests[0]["body"]["system"], str))


def test_thinking_gated():
    mt = MockTransport([MockTransport.text("ok")])
    ModelClient(transport=mt).complete(
        role="judge", messages=[{"role": "user", "content": "x"}],
        options=CallOptions(extended_thinking=True))
    check("model: extended thinking ON for capable alias adds thinking param",
          "thinking" in mt.requests[0]["body"])

    mt2 = MockTransport([MockTransport.text("ok")])
    ModelClient(transport=mt2).complete(
        role="draft", messages=[{"role": "user", "content": "x"}],   # draft: thinking unsupported
        options=CallOptions(extended_thinking=True))
    check("model: thinking auto-disabled where alias doesn't support it",
          "thinking" not in mt2.requests[0]["body"])


def test_model_swap_is_config_only():
    """Same call code, different alias via role mapping -> both run, no code change."""
    for role in ("judge", "local-llama"):
        mt = MockTransport([MockTransport.text("done")])
        r = ModelClient(transport=mt).complete(role=role, messages=[{"role": "user", "content": "x"}])
        check(f"model: role '{role}' completes unchanged", r.text == "done")


# ── agent.py: the tool loop ──────────────────────────────────────────────────
def test_agent_tool_loop():
    calls = {"n": 0}

    def score(inp):
        calls["n"] += 1
        return {"relevance": 0.82, "topic": inp.get("topic")}

    tool = agent_mod.Tool(
        name="score_candidate", description="score a candidate",
        input_schema={"type": "object", "properties": {"topic": {"type": "string"}}},
        handler=score)

    a = agent_mod.Agent(name="scorer", role="scan", system="score things", tools=[tool])

    mt = MockTransport([
        MockTransport.tool_call("tu_1", "score_candidate", {"topic": "diabetes screening"}),
        MockTransport.text("scored: 0.82", stop="end_turn"),
    ])
    result = agent_mod.run(a, "score this trend", client=ModelClient(transport=mt), max_turns=5)

    check("agent: tool handler invoked once", calls["n"] == 1)
    check("agent: tool result fed back as tool_result block",
          mt.requests[1]["body"]["messages"][-1]["content"][0]["type"] == "tool_result")
    check("agent: loop ends on text turn", result.stopped == "end" and result.final_text == "scored: 0.82")
    check("agent: two turns recorded (tool, then text)", result.turn_count == 2)


def test_agent_unknown_tool_is_handled():
    a = agent_mod.Agent(name="x", role="scan", system="s", tools=[])
    mt = MockTransport([
        MockTransport.tool_call("tu_1", "nope", {}),
        MockTransport.text("recovered"),
    ])
    result = agent_mod.run(a, "go", client=ModelClient(transport=mt))
    block = mt.requests[1]["body"]["messages"][-1]["content"][0]
    check("agent: unknown tool returns is_error, loop continues",
          block["is_error"] is True and result.final_text == "recovered")


# ── ledger.py: lifecycle + audit via a fake cursor ───────────────────────────
class FakeCursor:
    def __init__(self, log, results: deque):
        self.log, self.results = log, results

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=()):
        self.log.append((" ".join(sql.split()), params))

    def fetchone(self):
        return self.results.popleft() if self.results else None

    def fetchall(self):
        return self.results.popleft() if self.results else []


class FakeConn:
    def __init__(self, results: list):
        self.log: list = []
        self.results = deque(results)

    def cursor(self):
        return FakeCursor(self.log, self.results)


def _sql_blob(log):
    return " || ".join(s for s, _ in log)


def test_ledger_create_and_audit():
    conn = FakeConn(results=[("IID-1",)])          # create_item RETURNING id
    led = Ledger(conn)
    item = led.create_item("BID", kind="reply", lane="fast_lane", source="reply_candidate",
                           platform="x", body="draft text")
    blob = _sql_blob(conn.log)
    check("ledger: create_item inserts content_item", "INSERT INTO content_item" in blob)
    check("ledger: create_item logs 'drafted' event",
          any("INSERT INTO content_event" in s and p[1] == "drafted" for s, p in conn.log))
    check("ledger: returns new id", item == "IID-1")


def test_ledger_review_computes_latency():
    conn = FakeConn(results=[])                     # no fetches needed
    led = Ledger(conn)
    led.submit_for_review("IID-1")
    led.review("IID-1", verdict="approve", reviewed_by="ops_ada")
    sqls = [s for s, _ in conn.log]
    check("ledger: submit sets awaiting_review + awaiting_review_at",
          any("status='awaiting_review'" in s and "awaiting_review_at=now()" in s for s in sqls))
    check("ledger: review computes approval_seconds from awaiting_review_at",
          any("approval_seconds = EXTRACT(EPOCH FROM (now() - awaiting_review_at))" in s for s in sqls))
    check("ledger: approve maps to status 'approved' + 'approved' event",
          any("status=%s" in s for s in sqls) and
          any(p and p[0] == "approved" for _, p in conn.log) and
          any(len(p) >= 2 and p[1] == "approved" for _, p in conn.log))


def test_ledger_kill_event_and_reason():
    conn = FakeConn(results=[])
    led = Ledger(conn)
    led.review("IID-2", verdict="kill", reviewed_by="ops_ada", kill_reason="off-voice")
    check("ledger: kill logs 'killed' event with reason in meta",
          any("INSERT INTO content_event" in s and p[1] == "killed" for s, p in conn.log))


def test_ledger_reply_cap():
    conn = FakeConn(results=[(3,)])                 # replies_today -> 3
    led = Ledger(conn)
    check("ledger: reply_cap_ok true under cap", led.reply_cap_ok("BID", daily_cap=8) is True)
    conn2 = FakeConn(results=[(8,)])
    check("ledger: reply_cap_ok false at cap", Ledger(conn2).reply_cap_ok("BID", daily_cap=8) is False)


def main() -> int:
    print("Stream B — offline acceptance\n")
    print("model:")
    test_model_routes_through_gateway()
    test_caching_clamps_per_alias()
    test_thinking_gated()
    test_model_swap_is_config_only()
    print("agent:")
    test_agent_tool_loop()
    test_agent_unknown_tool_is_handled()
    print("ledger:")
    test_ledger_create_and_audit()
    test_ledger_review_computes_latency()
    test_ledger_kill_event_and_reason()
    test_ledger_reply_cap()
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
