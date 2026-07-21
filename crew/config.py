"""crew/config.py — central, env-driven configuration for the crew runtime.

The model is a *config* choice, never hardcoded at a call site. Each logical
agent role maps to a gateway alias (see gateway/litellm-config.yaml). The
capability registry below declares what each alias's underlying model supports,
so Claude-only features degrade gracefully when an alias is repointed at a
non-Claude model — that is the whole point of the capability-flag design.

To swap a model: change the alias's target in the gateway config and, if its
capabilities differ, update ONE row in CAPABILITIES here. No call site changes.
"""
from __future__ import annotations

import os
from dataclasses import dataclass


# Gateway seam: the crew talks to the LiteLLM proxy, which speaks the Anthropic
# Messages API. Swapping the underlying model is a gateway-config change.
GATEWAY_BASE_URL = os.environ.get("ANTHROPIC_BASE_URL", "http://localhost:4000")
GATEWAY_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "sk-noauth")
ANTHROPIC_VERSION = "2023-06-01"

# Model tiers (env-overridable gateway aliases).
_JUDGE  = os.environ.get("MODEL_JUDGE",  "crew-judge")     # strongest available
_DRAFT  = os.environ.get("MODEL_DRAFT",  "crew-draft")     # strong general model
_SCAN   = os.environ.get("MODEL_SCAN",   "crew-scan")      # cheap, high-volume
_VISION = os.environ.get("MODEL_VISION", "crew-vision")    # Claude vision, same gateway

# Logical role -> gateway alias. Roles are stable; the alias they point at is not.
# The three tiers (judge/draft/scan) are kept for existing callers; the decisions.md §5 agent
# roles map onto them, so every model call is routed by the routing table rather than ad hoc.
ROLE_ALIASES = {
    # tiers
    "judge": _JUDGE, "draft": _DRAFT, "scan": _SCAN, "vision": _VISION,
    # decisions.md §5 routing table — agent role -> tier
    "guardian":     _JUDGE,   "analyst":  _JUDGE,                     # the gate must not be cheap
    "researcher":   _DRAFT,   "editor":   _DRAFT,   "responder": _DRAFT,   # writing and reasoning
    "scout":        _SCAN,                                            # high volume, low stakes
    "art_director": _VISION,                                          # Art Director + Guardian card pass
}

TIMEZONE = os.environ.get("CREW_TZ", "Africa/Lagos")
BUSINESS_HOURS = (int(os.environ.get("BIZ_START", "8")), int(os.environ.get("BIZ_END", "18")))


@dataclass(frozen=True)
class Capabilities:
    """What an alias's underlying model can do. Requested features are clamped
    to these, so a non-Claude alias simply ignores Claude-only options."""
    provider: str                       # 'anthropic' | 'other'
    prompt_caching: bool = False
    extended_thinking: bool = False


# Per-alias capability registry. Keyed by the gateway alias string.
# v1: all aliases point at Claude, so all support caching/thinking.
CAPABILITIES: dict[str, Capabilities] = {
    "crew-judge":  Capabilities(provider="anthropic", prompt_caching=True, extended_thinking=True),
    "crew-draft":  Capabilities(provider="anthropic", prompt_caching=True, extended_thinking=False),
    "crew-scan":   Capabilities(provider="anthropic", prompt_caching=True, extended_thinking=False),
    "crew-vision": Capabilities(provider="anthropic", prompt_caching=True, extended_thinking=False),
    # Example of a later swap target — non-Claude, no Claude-only features:
    "local-llama": Capabilities(provider="other", prompt_caching=False, extended_thinking=False),
}


def capabilities_for(alias: str) -> Capabilities:
    """Unknown aliases default to a conservative 'other' profile so a typo or a
    newly-added model never silently assumes Claude features."""
    return CAPABILITIES.get(alias, Capabilities(provider="other"))
