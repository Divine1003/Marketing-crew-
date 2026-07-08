"""scanner/models.py — normalized shapes passed between scan stages."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class RawItem:
    """One thing the scanner pulled, normalized across sources."""
    source: str                       # 'x' | 'linkedin' | 'news:<domain>' | 'events:<site>'
    bucket: str                       # brand_competitor | health_news | trends | events
    text: str
    source_url: str | None = None
    platform: str | None = None       # linkedin|x|instagram|facebook (None for news/events)
    author_handle: str | None = None
    author_followers: int | None = None
    published_at: str | None = None   # ISO8601
    hashtags: list[str] = field(default_factory=list)
    event: dict | None = None         # {event_date, cfp_deadline, reg_deadline, location, action_type, est_cost_ngn}
    extra: dict = field(default_factory=dict)


@dataclass
class Classified:
    source_kind: str                  # trend | reply_candidate | event | research
    content_kind: str | None          # trend_post | reply | event | None(=research, not surfaced)
    lane: str | None                  # fast_lane | digest | None
    platform: str | None
    opportunity_type: str | None = None   # for reply_candidate


@dataclass
class ScoreResult:
    relevance: float
    risk: float
    half_life_hours: float
    surface: bool
    reason: str
    subscores: dict = field(default_factory=dict)
