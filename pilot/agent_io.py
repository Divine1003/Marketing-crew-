"""pilot/agent_io.py — talk to the model, get structured data back, store locally.

The pilot runs WITHOUT the production DB: artifacts and approval decisions land in
a local folder (a lightweight stand-in for the ledger). The same generators can
later write to the real ledger unchanged — they return data; the store persists it.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from model import CallOptions, ModelClient


def complete_json(client: ModelClient, *, role: str, system: str, user: str,
                  max_tokens: int = 3000):
    """One model turn that must return JSON. Tolerant of fences/preamble/trailing
    prose; retries once, more firmly, if the reply isn't valid JSON."""
    def _call(sys_text, user_text):
        return client.complete(
            role=role, system=sys_text,
            messages=[{"role": "user", "content": [{"type": "text", "text": user_text}]}],
            options=CallOptions(max_tokens=max_tokens),
        ).text

    raw = _call(system, user)
    try:
        return parse_json(raw)
    except (json.JSONDecodeError, ValueError):
        firm_sys = system + ("\n\nCRITICAL: Respond with ONLY valid JSON — no prose, no code "
                             "fences, no explanation before or after. Start your reply with "
                             "the opening brace or bracket.")
        raw2 = _call(firm_sys, user + "\n\nReturn ONLY the JSON, nothing else.")
        try:
            return parse_json(raw2)
        except (json.JSONDecodeError, ValueError) as e:
            snippet = ((raw2 or raw or "")[:300]).replace("\n", " ")
            raise RuntimeError(
                "model did not return JSON after a retry. This is usually transient — "
                f"re-run. First 300 chars of the reply: {snippet!r}") from e


def parse_json(text: str):
    t = (text or "").strip()
    t = re.sub(r"```(?:json)?", "", t).strip()      # drop code fences
    starts = [i for i in (t.find("{"), t.find("[")) if i >= 0]
    if starts:
        t = t[min(starts):]
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        # tolerate trailing prose after the JSON value (e.g. "…}  Here's the brief.")
        return json.JSONDecoder().raw_decode(t)[0]


class PilotStore:
    """Local artifact + decision store (no Postgres needed for the pilot)."""
    def __init__(self, out_dir: str | Path):
        self.dir = Path(out_dir)
        self.dir.mkdir(parents=True, exist_ok=True)

    def write(self, name: str, content: str) -> str:
        p = self.dir / name
        p.write_text(content)
        return str(p)

    def record_decision(self, record: dict) -> None:
        record = {"at": datetime.now(timezone.utc).isoformat(), **record}
        with (self.dir / "decisions.jsonl").open("a") as f:
            f.write(json.dumps(record) + "\n")
