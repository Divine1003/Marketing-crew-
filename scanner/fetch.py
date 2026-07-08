"""scanner/fetch.py — pull raw items from sources, normalized to RawItem.

Fetchers follow the locked read/write line: RSS + browser-scrape for the public
web (no ban risk on reads), cheap third-party read APIs where needed, and NEVER
the metered X firehose at scan volume. Nothing here authenticates as the brand.

Offline/tests use FixtureFetcher. RSSFetcher uses only the stdlib so the runtime
has no feed dependency. Scrape/ReadApi are interface stubs with guidance — real
implementations are network-bound and provider-specific.
"""
from __future__ import annotations

import json
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse

from models import RawItem

HERE = Path(__file__).resolve().parent


class FixtureFetcher:
    """Reads pre-canned RawItems from JSON (offline). Each record is RawItem-shaped."""

    def __init__(self, records: list[dict]):
        self.records = records

    @classmethod
    def from_file(cls, path: Path) -> "FixtureFetcher":
        return cls(json.loads(Path(path).read_text()))

    def fetch(self, source_cfg: dict, bucket: str) -> list[RawItem]:
        name = source_cfg.get("name")
        out = []
        for r in self.records:
            if name and r.get("_source_name") and r["_source_name"] != name:
                continue
            data = {k: v for k, v in r.items() if not k.startswith("_")}
            data.setdefault("bucket", bucket)
            out.append(RawItem(**data))
        return out


class RSSFetcher:
    """Stdlib RSS/Atom reader -> RawItem (bucket=health_news typically)."""

    def fetch(self, source_cfg: dict, bucket: str) -> list[RawItem]:  # pragma: no cover - network
        url = source_cfg["url"]
        domain = urlparse(url).netloc
        with urllib.request.urlopen(url, timeout=20) as resp:
            root = ET.fromstring(resp.read())
        items = []
        # RSS <item> and Atom <entry>
        for node in root.iter():
            tag = node.tag.split("}")[-1]
            if tag not in ("item", "entry"):
                continue
            title = _first_text(node, ("title",))
            summary = _first_text(node, ("description", "summary"))
            link = _first_text(node, ("link",)) or _atom_link(node)
            pub = _first_text(node, ("pubDate", "published", "updated"))
            items.append(RawItem(
                source=f"news:{domain}", bucket=bucket,
                text=" ".join(t for t in (title, summary) if t),
                source_url=link, published_at=pub,
            ))
        return items


class ScrapeFetcher:
    def fetch(self, source_cfg: dict, bucket: str) -> list[RawItem]:
        raise NotImplementedError(
            "ScrapeFetcher is network-bound. Use the existing headed-Playwright "
            "setup for public pages (reads only, no brand auth). Stubbed for v1 offline build."
        )


class ReadApiFetcher:
    def fetch(self, source_cfg: dict, bucket: str) -> list[RawItem]:
        raise NotImplementedError(
            f"ReadApiFetcher needs provider {source_cfg.get('provider')!r}. Use a cheap "
            "third-party X read API, NOT the metered firehose. Stubbed for v1 offline build."
        )


def get_fetcher(kind: str):
    return {
        "fixture": None,                # supplied explicitly in tests
        "rss": RSSFetcher(),
        "scrape": ScrapeFetcher(),
        "read_api": ReadApiFetcher(),
    }.get(kind)


# ── tiny XML helpers ─────────────────────────────────────────────────────────
def _first_text(node, tags) -> str | None:
    for child in node:
        if child.tag.split("}")[-1] in tags and (child.text or "").strip():
            return child.text.strip()
    return None


def _atom_link(node) -> str | None:
    for child in node:
        if child.tag.split("}")[-1] == "link" and child.get("href"):
            return child.get("href")
    return None
