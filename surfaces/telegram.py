"""surfaces/telegram.py — Telegram delivery + approval capture.

Sends artifacts (as a short message + the full file as a document) and an approval
prompt with inline Approve / Request-changes buttons, then long-polls getUpdates
for the tap. Long-polling means it works from a laptop with NO public webhook —
which is what the local pilot needs.

RealTelegramTransport hits the Bot API (needs `requests` + a bot token).
InMemoryTelegramTransport records calls and replays scripted updates, so the
whole flow is testable offline with no network.
"""
from __future__ import annotations

import json
import time
from typing import Protocol, runtime_checkable

APPROVE, CHANGES = "approve", "changes"
_APPROVAL_KEYBOARD = {"inline_keyboard": [[
    {"text": "✅ Approve", "callback_data": APPROVE},
    {"text": "✏️ Request changes", "callback_data": CHANGES},
]]}


@runtime_checkable
class TelegramTransport(Protocol):
    def call(self, method: str, payload: dict) -> dict: ...
    def upload(self, method: str, fields: dict, file_path: str) -> dict: ...


class RealTelegramTransport:  # pragma: no cover - network
    def __init__(self, token: str):
        self.base = f"https://api.telegram.org/bot{token}"

    def _requests(self):
        try:
            import requests
        except ModuleNotFoundError as e:
            raise RuntimeError("pip install requests to send to Telegram") from e
        return requests

    def call(self, method: str, payload: dict) -> dict:
        return self._requests().post(f"{self.base}/{method}", json=payload, timeout=65).json()

    def upload(self, method: str, fields: dict, file_path: str) -> dict:
        with open(file_path, "rb") as fh:
            return self._requests().post(
                f"{self.base}/{method}", data=fields, files={"document": fh}, timeout=65
            ).json()


class InMemoryTelegramTransport:
    """Offline: records calls; replays queued updates for getUpdates."""
    def __init__(self, updates: list[dict] | None = None):
        self.calls: list[tuple[str, dict]] = []
        self.uploads: list[tuple[str, dict, str]] = []
        self._updates = list(updates or [])
        self._mid = 0

    def call(self, method: str, payload: dict) -> dict:
        self.calls.append((method, payload))
        if method == "getUpdates":
            offset = payload.get("offset", 0)
            batch = [u for u in self._updates if u.get("update_id", 0) >= offset]
            return {"ok": True, "result": batch}
        self._mid += 1
        return {"ok": True, "result": {"message_id": self._mid}}

    def upload(self, method: str, fields: dict, file_path: str) -> dict:
        self.uploads.append((method, fields, file_path))
        self._mid += 1
        return {"ok": True, "result": {"message_id": self._mid}}


class TelegramClient:
    def __init__(self, chat_id: str, transport: TelegramTransport):
        self.chat_id = chat_id
        self.t = transport
        self._offset = 0        # persists across await calls so nothing is re-read

    def send_message(self, text: str, *, approval: bool = False, parse_mode: str | None = None) -> int:
        payload = {"chat_id": self.chat_id, "text": text, "disable_web_page_preview": True}
        if parse_mode:
            payload["parse_mode"] = parse_mode
        if approval:
            payload["reply_markup"] = _APPROVAL_KEYBOARD
        return self.t.call("sendMessage", payload).get("result", {}).get("message_id", 0)

    def send_document(self, file_path: str, caption: str | None = None, *,
                      approval: bool = False, parse_mode: str | None = None) -> int:
        """Send a file. With approval=True the Approve/Request-changes buttons render
        directly beneath the document in the chat."""
        fields = {"chat_id": self.chat_id}
        if caption:
            fields["caption"] = caption
        if parse_mode:
            fields["parse_mode"] = parse_mode
        if approval:
            fields["reply_markup"] = json.dumps(_APPROVAL_KEYBOARD)   # form-data wants a JSON string
        return self.t.upload("sendDocument", fields, file_path).get("result", {}).get("message_id", 0)

    def await_decision(self, *, timeout_s: int = 600, poll_s: int = 3) -> str | None:
        """Long-poll for the Approve / Request-changes tap. Returns 'approve',
        'changes', or None on timeout."""
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            res = self.t.call("getUpdates", {"offset": self._offset, "timeout": poll_s})
            for upd in res.get("result", []):
                self._offset = max(self._offset, upd.get("update_id", 0) + 1)
                cq = upd.get("callback_query")
                if cq and cq.get("data") in (APPROVE, CHANGES):
                    self.t.call("answerCallbackQuery", {"callback_query_id": cq.get("id", "")})
                    return cq["data"]
            if not res.get("result"):
                time.sleep(min(poll_s, 1))
        return None

    def await_text_reply(self, *, timeout_s: int = 900, poll_s: int = 3) -> str | None:
        """Long-poll for the next text message from the chat (the change notes).
        Returns the text, or None on timeout. Skips callbacks/non-text updates."""
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            res = self.t.call("getUpdates", {"offset": self._offset, "timeout": poll_s})
            for upd in res.get("result", []):
                self._offset = max(self._offset, upd.get("update_id", 0) + 1)
                text = (upd.get("message") or {}).get("text")
                if text and text.strip():
                    return text.strip()
            if not res.get("result"):
                time.sleep(min(poll_s, 1))
        return None
