"""scanner/scan.py — the hourly green-tier scan, end to end.

Per item:  classify -> NO-GO SCREEN (first) -> score -> log scan_item -> if
surfaced, create a drafted content_item linked back to the scan row. Nothing is
drafted/posted here; surfacing just means "worth a human's attention later".

The ledger is injected (duck-typed: brand_id, log_scan, create_item) so this runs
in tests with a fake ledger and no DB. Business-hours gating keeps it on the
Lagos-WAT, business-day, business-hour cron.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from classify import classify
from fetch import FixtureFetcher, get_fetcher
from models import RawItem
from no_go import NoGoScreen
from score import Scorer

HERE = Path(__file__).resolve().parent
_DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def load_settings() -> dict:
    return yaml.safe_load((HERE / "sources.yaml").read_text())


def is_business_hours(now: datetime, settings: dict) -> bool:
    s = settings["settings"]
    tz = ZoneInfo(s.get("timezone", "Africa/Lagos"))
    local = now.astimezone(tz)
    start, end = s.get("business_hours", [8, 19])
    days = set(s.get("business_days", _DAYS[:5]))
    return _DAYS[local.weekday()] in days and start <= local.hour < end


def run_once(ledger, settings: dict | None = None,
             items: list[RawItem] | None = None,
             fixture_fetcher: FixtureFetcher | None = None,
             brand_slug: str = "plural-health") -> dict:
    """Run one scan pass. Pass `items` (or a fixture_fetcher) for offline runs;
    otherwise the real fetchers pull per source."""
    settings = settings or load_settings()
    s = settings["settings"]
    screen = NoGoScreen.load()   # competitors come from canon/brand.yaml (single source)
    scorer = Scorer.load()
    brand_id = ledger.brand_id(brand_slug)
    primary = s.get("primary_platform", "linkedin")

    raw: list[RawItem] = list(items) if items is not None else _gather(settings, fixture_fetcher)

    summary = {"scanned": 0, "no_go": 0, "surfaced": 0, "logged_only": 0, "by_kind": {}}

    for item in raw:
        summary["scanned"] += 1
        cls = classify(item, primary_platform=primary)

        # ── NO-GO SCREEN FIRST — record and never surface on a hit ──
        hit = screen.check(item.text)
        if hit:
            summary["no_go"] += 1
            ledger.log_scan(brand_id, source=item.source, source_url=item.source_url,
                            raw=_raw(item), classified_as=cls.source_kind,
                            no_go_hit=hit, surfaced=False)
            continue

        # research feeds the Friday brief; logged, not surfaced as an approval item
        if cls.source_kind == "research":
            ledger.log_scan(brand_id, source=item.source, source_url=item.source_url,
                            raw=_raw(item), classified_as="research", surfaced=False)
            summary["logged_only"] += 1
            continue

        result = scorer.score(item, cls)
        scan_id = ledger.log_scan(
            brand_id, source=item.source, source_url=item.source_url, raw=_raw(item),
            classified_as=cls.source_kind, relevance=result.relevance, risk=result.risk,
            surfaced=result.surface,
        )

        if not result.surface:
            summary["logged_only"] += 1
            continue

        ledger.create_item(
            brand_id, kind=cls.content_kind, lane=cls.lane, source=cls.source_kind,
            platform=cls.platform, target_post_url=item.source_url if cls.content_kind == "reply" else None,
            relevance=result.relevance, risk=result.risk, half_life_hours=result.half_life_hours,
            origin_scan_id=scan_id, actor="agent", actor_id="scanner",
        )
        summary["surfaced"] += 1
        summary["by_kind"][cls.content_kind] = summary["by_kind"].get(cls.content_kind, 0) + 1

    return summary


def _gather(settings: dict, fixture: FixtureFetcher | None) -> list[RawItem]:  # pragma: no cover - network
    out: list[RawItem] = []
    for bucket, cfg in settings.get("buckets", {}).items():
        for src in cfg.get("sources", []):
            fetcher = fixture or get_fetcher(src.get("type"))
            if fetcher is None:
                continue
            out.extend(fetcher.fetch(src, bucket))
    return out


def _raw(item: RawItem) -> dict:
    return {
        "text": item.text, "platform": item.platform, "hashtags": item.hashtags,
        "author_handle": item.author_handle, "author_followers": item.author_followers,
        "published_at": item.published_at, "bucket": item.bucket, **item.extra,
    }


def main() -> int:  # pragma: no cover - needs DB
    import sys
    sys.path.insert(0, str(HERE.parent / "crew"))
    from ledger import Ledger
    settings = load_settings()
    now = datetime.now(ZoneInfo("UTC"))
    if not is_business_hours(now, settings):
        print("outside Lagos business hours; skipping scan")
        return 0
    led = Ledger.connect()
    print(run_once(led, settings))
    led.conn.commit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
