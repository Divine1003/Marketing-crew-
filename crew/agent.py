"""crew/agent.py — the agentic loop, in our layer (not buried in an SDK).

A minimal, portable harness: an Agent has a system prompt, a role (-> model
alias), tools, and capability options. `run()` drives the standard loop —
model turn -> if tool_use, dispatch each tool and feed results back -> repeat
until the model stops with text or max_turns is hit.

Keeping this ours (per the locked decision) means the crew's agents, tools, and
control flow survive a later swap of the underlying harness (Agent SDK, CrewAI,
LangGraph) — only model.py's transport would change.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from model import CallOptions, ModelClient, ModelResponse


@dataclass
class Tool:
    name: str
    description: str
    input_schema: dict                         # JSON Schema for the tool input
    handler: Callable[[dict], Any]             # (input) -> result (json-serializable)

    def spec(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }


@dataclass
class Agent:
    name: str
    role: str                                  # 'judge' | 'draft' | 'scan'
    system: str
    tools: list[Tool] = field(default_factory=list)
    options: CallOptions = field(default_factory=CallOptions)


@dataclass
class Turn:
    response: ModelResponse
    tool_results: list[dict] = field(default_factory=list)


@dataclass
class RunResult:
    final_text: str
    turns: list[Turn]
    stopped: str                               # 'end' | 'max_turns'

    @property
    def turn_count(self) -> int:
        return len(self.turns)


def run(
    agent: Agent,
    user_input: str | list[dict],
    client: ModelClient | None = None,
    max_turns: int = 8,
) -> RunResult:
    client = client or ModelClient()
    tool_map = {t.name: t for t in agent.tools}
    tool_specs = [t.spec() for t in agent.tools] or None

    messages: list[dict] = [
        {"role": "user", "content": user_input if isinstance(user_input, list)
         else [{"type": "text", "text": user_input}]}
    ]
    turns: list[Turn] = []

    for _ in range(max_turns):
        resp = client.complete(
            role=agent.role,
            messages=messages,
            system=agent.system,
            tools=tool_specs,
            options=agent.options,
        )
        # Record the assistant turn in the running transcript.
        messages.append({"role": "assistant", "content": resp.raw.get("content", [])})

        if not resp.wants_tools:
            turns.append(Turn(response=resp))
            return RunResult(final_text=resp.text, turns=turns, stopped="end")

        # Dispatch each requested tool and feed results back.
        results_blocks, recorded = [], []
        for call in resp.tool_uses:
            tool = tool_map.get(call["name"])
            if tool is None:
                result = {"error": f"unknown tool {call['name']!r}"}
                is_error = True
            else:
                try:
                    result = tool.handler(call["input"])
                    is_error = False
                except Exception as e:  # tools must not crash the loop
                    result = {"error": str(e)}
                    is_error = True
            recorded.append({"tool": call["name"], "input": call["input"], "result": result})
            results_blocks.append({
                "type": "tool_result",
                "tool_use_id": call["id"],
                "content": _as_text(result),
                "is_error": is_error,
            })
        turns.append(Turn(response=resp, tool_results=recorded))
        messages.append({"role": "user", "content": results_blocks})

    return RunResult(final_text=turns[-1].response.text if turns else "",
                     turns=turns, stopped="max_turns")


def _as_text(result: Any) -> str:
    import json
    return result if isinstance(result, str) else json.dumps(result, default=str)
