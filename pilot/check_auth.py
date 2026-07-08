"""pilot/check_auth.py — which billing path will the pilot use?

Run this before a real pilot run to avoid the classic double-pay mistake: if
ANTHROPIC_API_KEY is set, it silently overrides your subscription and bills API
credits. This prints the active path and how to fix it. With --live it does one
tiny Agent SDK call to prove the subscription route actually works end to end.

  python pilot/check_auth.py            # config-only, spends nothing
  python pilot/check_auth.py --live     # 1-token subscription test
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import sys
from pathlib import Path


def inspect_auth(env: dict | None = None) -> dict:
    env = env if env is not None else os.environ
    api_key = bool(env.get("ANTHROPIC_API_KEY"))
    sdk = importlib.util.find_spec("claude_agent_sdk") is not None
    cli = shutil.which("claude")
    if api_key:
        path = "API KEY (pay-as-you-go) — unset ANTHROPIC_API_KEY to use your subscription"
    elif sdk:
        path = "SUBSCRIPTION via Agent SDK (--sdk) — good"
    else:
        path = "none yet — pip install claude-agent-sdk for the subscription path"
    return {
        "api_key_set": api_key,
        "base_url": env.get("ANTHROPIC_BASE_URL", "(default)"),
        "sdk_installed": sdk,
        "claude_cli_on_path": cli or "(not found — the SDK bundles one, so this is OK)",
        "active_path": path,
    }


def _print(info: dict) -> None:
    print("Auth check")
    print("-" * 48)
    print(f"  ANTHROPIC_API_KEY set : {info['api_key_set']}"
          + ("   <- shadows subscription!" if info["api_key_set"] else ""))
    print(f"  ANTHROPIC_BASE_URL    : {info['base_url']}")
    print(f"  claude-agent-sdk      : {'installed' if info['sdk_installed'] else 'NOT installed'}")
    print(f"  claude CLI on PATH    : {info['claude_cli_on_path']}")
    print(f"  -> pilot will use     : {info['active_path']}")
    if info["api_key_set"]:
        print("\n  To use your subscription: Remove-Item Env:ANTHROPIC_API_KEY  (PowerShell)")
    if not info["sdk_installed"]:
        print("\n  For --sdk: pip install claude-agent-sdk  (then: claude setup-token)")


def _live_check() -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "crew"))
    from model_sdk import AgentSDKClient
    if os.environ.pop("ANTHROPIC_API_KEY", None):
        print("  (unset ANTHROPIC_API_KEY so the subscription path is exercised)")
    try:
        resp = AgentSDKClient().complete(
            role="draft", system="Reply with exactly: OK",
            messages=[{"role": "user", "content": [{"type": "text", "text": "ping"}]}])
        print(f"  live Agent SDK call -> {resp.text!r}  ✅ subscription path works")
        return 0
    except Exception as e:  # pragma: no cover - needs the SDK + auth
        print(f"  live Agent SDK call FAILED: {e}")
        print("  fix: ensure Node.js is installed, `claude setup-token` has run, and "
              "claude-agent-sdk is pip-installed.")
        return 1


def main() -> int:
    info = inspect_auth()
    _print(info)
    if "--live" in sys.argv:
        print()
        return _live_check()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
