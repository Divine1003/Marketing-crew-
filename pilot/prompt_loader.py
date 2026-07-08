"""pilot/prompt_loader.py — load editable prompts from the repo's prompts/ folder.

Prompts live as plain-text files in prompts/ so they can be edited without touching
code. Placeholders use {{name}} and are filled at runtime; JSON examples keep normal
single braces. Unknown placeholders are left as-is.
"""
from __future__ import annotations

import re
from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parents[1] / "prompts"
_TOKEN = re.compile(r"\{\{\s*(\w+)\s*\}\}")


def load(name: str) -> str:
    return (PROMPTS_DIR / name).read_text(encoding="utf-8")


def render(name: str, **values) -> str:
    text = load(name)
    return _TOKEN.sub(lambda m: str(values.get(m.group(1), m.group(0))), text)
