"""crew/model_sdk.py — run the crew on your Claude subscription via the Agent SDK.

Drop-in alternative to crew.model.ModelClient: same `complete(role, messages,
system, ...)` shape, but routes through `claude_agent_sdk.query()` — which wraps
the Claude Code CLI and authenticates against your Pro/Max plan (the monthly Agent
SDK credit), instead of the pay-as-you-go Messages API + API key.

Compliance: this calls the Agent SDK itself (the sanctioned path). It does NOT
extract or forward a subscription/OAuth token into a raw HTTP client.

Gotcha handled by the caller: ANTHROPIC_API_KEY silently overrides subscription
auth, so pilot/run.py unsets it in-process when --sdk is used.

The SDK import is lazy so the rest of the repo imports fine without it installed,
and `query_fn` is injectable so this is testable offline (no Node/SDK/network).
"""
from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass


@dataclass
class _Resp:
    text: str
    stop_reason: str = "end_turn"


class AgentSDKClient:
    """Subscription-backed model client (mirror of crew.model.ModelClient.complete)."""

    def __init__(self, *, model: str | None = None, query_fn=None, options_cls=None):
        # model=None lets the Agent SDK use its default; override via PILOT_SDK_MODEL
        self._model = model or os.environ.get("PILOT_SDK_MODEL")
        self._query_fn = query_fn          # inject a fake async generator in tests
        self._options_cls = options_cls

    def complete(self, role: str, messages: list[dict], system: str | None = None,
                 tools: list[dict] | None = None, options=None, *,
                 allowed_tools: list[str] | None = None, max_turns: int = 8,
                 permission_mode: str | None = None) -> _Resp:
        # allowed_tools defaults to [] so every existing caller (e.g. Editor's caption) keeps NO tool
        # access, exactly as before. A caller that needs real tools — Researcher's web research — opts
        # in explicitly by passing allowed_tools=["WebSearch", "WebFetch"].
        prompt = self._flatten(messages)
        text = asyncio.run(self._run(prompt, system, allowed_tools=allowed_tools or [],
                                     max_turns=max_turns, permission_mode=permission_mode))
        return _Resp(text=text)

    # ── internals ─────────────────────────────────────────────────────────────
    async def _run(self, prompt: str, system: str | None, *, allowed_tools: list[str],
                   max_turns: int, permission_mode: str | None) -> str:
        query, Options = self._load()
        opts = None
        if Options is not None:
            kwargs = {"system_prompt": system, "max_turns": max_turns, "allowed_tools": allowed_tools}
            if permission_mode:
                kwargs["permission_mode"] = permission_mode
            if self._model:
                kwargs["model"] = self._model
            opts = Options(**kwargs)
        chunks: list[str] = []
        async for msg in query(prompt=prompt, options=opts):
            # duck-typed: real AssistantMessage.content = [TextBlock(text=...), ...]
            for block in getattr(msg, "content", None) or []:
                t = getattr(block, "text", None)
                if t:
                    chunks.append(t)
        return "".join(chunks).strip()

    def _load(self):
        if self._query_fn is not None:
            return self._query_fn, self._options_cls
        from claude_agent_sdk import ClaudeAgentOptions, query   # lazy: needs the SDK + Node
        return query, ClaudeAgentOptions

    @staticmethod
    def _flatten(messages: list[dict]) -> str:
        parts: list[str] = []
        for m in messages:
            content = m.get("content", "")
            if isinstance(content, str):
                parts.append(content)
            else:
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "text":
                        parts.append(block.get("text", ""))
        return "\n\n".join(p for p in parts if p)
