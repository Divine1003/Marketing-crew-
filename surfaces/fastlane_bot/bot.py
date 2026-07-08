"""surfaces/fastlane_bot/bot.py — the bot transport + action round-trip.

InMemoryBot is the offline default (captures sent cards, simulates taps). Real
Telegram/Slack transports are stubs for Track-0 tokens. apply_card_action writes
the human's verdict to the ledger: a fast-lane APPROVE means "posted it" — so it
records both the approval (for HITL latency) and posted_at + a content_event.
"""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from card import Card

VALID = {"approve", "edit", "kill"}


@runtime_checkable
class Bot(Protocol):
    def send_card(self, card: Card, text: str) -> str: ...


class InMemoryBot:
    """Offline transport: stores cards, lets tests simulate a tap."""
    def __init__(self):
        self.sent: list[tuple[Card, str]] = []

    def send_card(self, card: Card, text: str) -> str:
        self.sent.append((card, text))
        return card.card_id

    def cards(self) -> list[Card]:
        return [c for c, _ in self.sent]


class TelegramBot:  # pragma: no cover - needs token
    def __init__(self, token: str, chat_id: str):
        self.token, self.chat_id = token, chat_id

    def send_card(self, card: Card, text: str) -> str:
        raise NotImplementedError("Wire to Telegram Bot API once Track-0 provides the token.")


def apply_card_action(ledger, item_id: str, action: str, *, reviewed_by: str,
                      kill_reason: str | None = None, edited: bool = False,
                      external_post_id: str | None = None) -> str:
    """Round-trip a fast-lane tap into the ledger. Returns resulting status."""
    if action not in VALID:
        raise ValueError(f"action must be approve|edit|kill, got {action!r}")

    if action == "kill":
        if not (kill_reason and kill_reason.strip()):
            raise ValueError("kill requires a reason")
        ledger.review(item_id, verdict="kill", reviewed_by=reviewed_by, kill_reason=kill_reason)
        return "killed"

    if action == "edit":
        ledger.review(item_id, verdict="edit", reviewed_by=reviewed_by, edited=True)
        return "approved"

    # approve == "I posted it": record approval (HITL latency) + posted_at + event
    ledger.review(item_id, verdict="approve", reviewed_by=reviewed_by, edited=edited)
    ledger.mark_posted(item_id, external_post_id=external_post_id, actor="human", actor_id=reviewed_by)
    return "posted"
