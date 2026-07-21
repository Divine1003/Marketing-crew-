"""surfaces/review_screen.py — the weekly review, the four action tracks (Stream I).

Four things a reviewer can do, each with its own place (plan §5.2):
  • approve the whole post
  • reject the whole post (a reason about judgement)
  • act on one slide: accept, regenerate or reject (a scoped reason + a Drive ref)
  • approve, edit or reject the words (a reason about writing)

Every reject writes a SCOPED reason (post | words | image + slide) to review_feedback — feedback
that is not scoped teaches nothing. Rejecting or regenerating a slide touches that slide only. The
summary line composes itself: "Accept 1 and 2 · Regenerate 3 · Reject 4".

Approving marks nothing posted. Scheduling/posting is a separate, human step (confirm_scheduled /
confirm_posted).
"""
from __future__ import annotations

from datetime import datetime

import approvals
from art_director import regenerate_slide

VALID_SLIDE = {"accept", "regenerate", "reject"}
VALID_WORDS = {"approve", "edit", "reject"}


def approve_post(ledger, item_id, actor) -> str:
    return approvals.approve(ledger, item_id, actor)


def reject_post(ledger, item_id, actor, *, reason: str) -> None:
    if not reason:
        raise ValueError("rejecting a post needs a reason (about judgement)")
    ledger.add_review_feedback(item_id, scope="post", verdict="reject", reason=reason,
                               actor_handle=(actor or {}).get("handle"))
    ledger.set_item_state(item_id, "killed")


def slide_action(ledger, item_id, slide_index, action, *, reason: str | None = None,
                 drive_ref: str | None = None, slides: list | None = None, new_slide=None):
    """Act on one slide. regenerate/reject need a scoped reason and touch ONLY this slide."""
    if action not in VALID_SLIDE:
        raise ValueError(f"unknown slide action {action!r}")
    if action in ("regenerate", "reject") and not reason:
        raise ValueError("regenerating or rejecting a slide needs a scoped reason")
    if action != "accept":
        ledger.add_review_feedback(item_id, scope="image", slide_index=slide_index,
                                   verdict=action, reason=reason, drive_ref=drive_ref)
    if action in ("regenerate", "reject") and slides is not None:
        return regenerate_slide(slides, slide_index, new_slide)     # only slide_index changes
    return None


def words_action(ledger, item_id, action, *, reason: str | None = None) -> None:
    if action not in VALID_WORDS:
        raise ValueError(f"unknown words action {action!r}")
    if action in ("edit", "reject") and not reason:
        raise ValueError("editing or rejecting the words needs a reason (about writing)")
    if action != "approve":
        ledger.add_review_feedback(item_id, scope="words", verdict=action, reason=reason)
    if action == "reject":
        ledger.set_item_state(item_id, "killed")


def _join(nums: list[int]) -> str:
    s = [str(n) for n in nums]
    if len(s) == 1:
        return s[0]
    if len(s) == 2:
        return f"{s[0]} and {s[1]}"
    return ", ".join(s[:-1]) + f" and {s[-1]}"


def composing_summary(slide_decisions: dict[int, str]) -> str:
    """{1:'accept',2:'accept',3:'regenerate',4:'reject'} -> 'Accept 1 and 2 · Regenerate 3 · Reject 4'."""
    label = {"accept": "Accept", "regenerate": "Regenerate", "reject": "Reject"}
    parts = []
    for action in ("accept", "regenerate", "reject"):
        nums = sorted(i for i, a in slide_decisions.items() if a == action)
        if nums:
            parts.append(f"{label[action]} {_join(nums)}")
    return " · ".join(parts)


def confirm_scheduled(ledger, item_id, *, scheduled_for: datetime, by: str) -> None:
    """A human scheduled it on our own page: record the time. No link (none exists yet)."""
    ledger.record_scheduled(item_id, scheduled_for=scheduled_for, by=by)


def confirm_posted(ledger, item_id, *, posted_url: str, by: str) -> None:
    """A human posted a reply: record the pasted link."""
    ledger.record_posted(item_id, posted_url=posted_url, by=by)
