"""crew/model.py — the model seam.

A thin client over the Anthropic Messages API that ALWAYS talks to the LiteLLM
gateway (ANTHROPIC_BASE_URL). Callers pass a logical role ('judge'|'draft'|
'scan'); the client resolves the alias, applies capability flags clamped to what
that alias's model supports, and POSTs to {gateway}/v1/messages.

Why not import the Anthropic/Agent SDK here: keeping the transport explicit keeps
crew logic in our layer (a locked decision) and lets us swap to the Agent SDK,
CrewAI, or LangGraph later without rewriting agents. The wire format is identical
to what those SDKs send, so this is a drop-in: point ANTHROPIC_BASE_URL at the
gateway and the Agent SDK would route the same way.

Transport is injectable so offline tests run with no network (see MockTransport).
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol

import config as cfg

# A transport takes (url, headers, body_dict) and returns a response dict shaped
# like the Anthropic Messages API.
Transport = Callable[[str, dict, dict], dict]


class UrllibTransport:
    """Real transport: POST JSON via stdlib urllib (no third-party dep needed).
    The `anthropic` SDK is a drop-in replacement if you prefer it."""

    def __call__(self, url: str, headers: dict, body: dict) -> dict:
        data = json.dumps(body).encode()
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:  # pragma: no cover - network path
            detail = e.read().decode(errors="replace")
            raise RuntimeError(f"gateway HTTP {e.code}: {detail}") from e


@dataclass
class ModelResponse:
    text: str
    tool_uses: list[dict] = field(default_factory=list)   # [{id,name,input}]
    stop_reason: str | None = None
    raw: dict = field(default_factory=dict)

    @property
    def wants_tools(self) -> bool:
        return self.stop_reason == "tool_use" or bool(self.tool_uses)


@dataclass
class CallOptions:
    prompt_caching: bool = False
    extended_thinking: bool = False
    thinking_budget: int = 4000
    max_tokens: int = 1024
    temperature: float | None = None


class ModelClient:
    def __init__(self, transport: Transport | None = None):
        self.transport = transport or UrllibTransport()
        self.base_url = cfg.GATEWAY_BASE_URL.rstrip("/")
        self.endpoint = f"{self.base_url}/v1/messages"

    def _headers(self) -> dict:
        return {
            "content-type": "application/json",
            "x-api-key": cfg.GATEWAY_API_KEY,
            "anthropic-version": cfg.ANTHROPIC_VERSION,
        }

    def complete(
        self,
        role: str,
        messages: list[dict],
        system: str | None = None,
        tools: list[dict] | None = None,
        options: CallOptions | None = None,
    ) -> ModelResponse:
        """One model turn through the gateway. `role` -> alias -> capabilities."""
        opts = options or CallOptions()
        alias = cfg.ROLE_ALIASES.get(role, role)
        caps = cfg.capabilities_for(alias)

        # Clamp requested capabilities to what the alias actually supports.
        use_caching = opts.prompt_caching and caps.prompt_caching
        use_thinking = opts.extended_thinking and caps.extended_thinking

        body: dict[str, Any] = {
            "model": alias,
            "max_tokens": opts.max_tokens,
            "messages": messages,
        }
        if opts.temperature is not None:
            body["temperature"] = opts.temperature

        if system is not None:
            if use_caching:
                # cache the system prompt (largest stable prefix)
                body["system"] = [
                    {"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}
                ]
            else:
                body["system"] = system

        if tools:
            body["tools"] = tools

        if use_thinking:
            body["thinking"] = {"type": "enabled", "budget_tokens": opts.thinking_budget}

        raw = self.transport(self.endpoint, self._headers(), body)
        return self._parse(raw)

    @staticmethod
    def _parse(raw: dict) -> ModelResponse:
        text_parts, tool_uses = [], []
        for block in raw.get("content", []):
            btype = block.get("type")
            if btype == "text":
                text_parts.append(block.get("text", ""))
            elif btype == "tool_use":
                tool_uses.append({
                    "id": block.get("id"),
                    "name": block.get("name"),
                    "input": block.get("input", {}),
                })
        return ModelResponse(
            text="".join(text_parts),
            tool_uses=tool_uses,
            stop_reason=raw.get("stop_reason"),
            raw=raw,
        )


# ── Offline transport for tests / dev ────────────────────────────────────────
class MockTransport:
    """Scriptable transport. Each call pops the next canned response; every
    request is recorded so tests can assert URL, headers, and body shape (e.g.
    that the call routed through the gateway and that cache_control was set)."""

    def __init__(self, responses: list[dict]):
        self._responses = list(responses)
        self.requests: list[dict] = []

    def __call__(self, url: str, headers: dict, body: dict) -> dict:
        import copy
        # Snapshot: the agent loop mutates `messages` in place across turns, so a
        # reference would let later turns corrupt earlier recorded requests.
        self.requests.append({"url": url, "headers": dict(headers), "body": copy.deepcopy(body)})
        if not self._responses:
            raise AssertionError("MockTransport ran out of scripted responses")
        return self._responses.pop(0)

    @staticmethod
    def text(s: str, stop: str = "end_turn") -> dict:
        return {"content": [{"type": "text", "text": s}], "stop_reason": stop}

    @staticmethod
    def tool_call(tool_id: str, name: str, tool_input: dict) -> dict:
        return {
            "content": [{"type": "tool_use", "id": tool_id, "name": name, "input": tool_input}],
            "stop_reason": "tool_use",
        }
