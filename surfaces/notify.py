"""surfaces/notify.py — the "pack ready" ping (and the SLA nudge later).

Composes the Friday notification that a new content pack is staged and how many
rows await review, then dispatches through a pluggable Notifier. ConsoleNotifier
is the offline default; real Slack/Telegram/email transports are thin stubs to
fill in once Track-0 hands over the bot tokens.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable


@dataclass
class PackSummary:
    total: int
    awaiting_review: int
    by_platform: dict[str, int] = field(default_factory=dict)
    runbook_path: str = ""
    pack_label: str = "this week"
    review_by: str | None = None      # SLA: human-readable deadline


@runtime_checkable
class Notifier(Protocol):
    def send(self, subject: str, body: str) -> None: ...


class ConsoleNotifier:
    """Offline/default: captures messages instead of sending."""
    def __init__(self):
        self.sent: list[tuple[str, str]] = []

    def send(self, subject: str, body: str) -> None:
        self.sent.append((subject, body))
        print(f"\n[notify] {subject}\n{body}")


class SlackNotifier:  # pragma: no cover - needs token/webhook
    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url

    def send(self, subject: str, body: str) -> None:
        raise NotImplementedError("Wire to Slack webhook once Track-0 provides it.")


def build_pack_ready(summary: PackSummary) -> tuple[str, str]:
    plats = ", ".join(f"{n} {p}" for p, n in sorted(summary.by_platform.items())) or "—"
    subject = f"📦 Content pack ready — {summary.awaiting_review} awaiting review"
    lines = [
        f"The {summary.pack_label} pack is staged: {summary.total} items ({plats}).",
        f"{summary.awaiting_review} awaiting your review.",
    ]
    if summary.review_by:
        lines.append(f"SLA: please review by {summary.review_by}.")
    if summary.runbook_path:
        lines.append(f"Runbook: {summary.runbook_path}")
    lines.append("Post manually via native composers; status round-trips into the ledger.")
    return subject, "\n".join(lines)


def notify_pack_ready(notifier: Notifier, summary: PackSummary) -> tuple[str, str]:
    subject, body = build_pack_ready(summary)
    notifier.send(subject, body)
    return subject, body
