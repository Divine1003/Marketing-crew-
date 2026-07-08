#!/usr/bin/env python3
"""db/seed.py — Stream A seeder.

Idempotent, re-runnable population of:
  • brand            (single brand: plural-health)
  • brand_canon      (voice / no_go / locked_decision / approved_claim docs, embedded)
  • target           (KPI config from canon/targets.yaml)

Canon and targets in the repo are the source of truth. Re-seeding deactivates
the prior active rows for each logical doc / the brand's targets and inserts a
fresh version, so `WHERE active` always reflects what's on disk.

Parsing and validation are pure (no DB), so --dry-run exercises the whole
pipeline — front-matter, heading-split, enum validation, embedding generation —
without a database or network (embeddings default to the offline provider).

Usage:
    python db/seed.py                 # seed everything
    python db/seed.py --dry-run       # parse + validate + embed, touch no DB
    python db/seed.py --only canon    # canon only   (also: brand | targets)
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

# Make sibling packages importable (crew/embeddings.py, db/conn.py)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "crew"))
sys.path.insert(0, str(ROOT / "db"))

from embeddings import get_embedder, to_pgvector  # noqa: E402

CANON_DIR = ROOT / "canon"
BRAND_SLUG = "plural-health"
BRAND_NAME = "Plural Health"

# Enum value sets mirrored from 0001_init.sql so we fail loudly on a typo here
# rather than at the database boundary.
CANON_TYPES = {"voice", "no_go", "approved_claim", "locked_decision"}
PLATFORMS = {"linkedin", "x", "instagram", "facebook"}
METRICS = {
    "reach", "impressions", "engagement_rate", "follower_growth", "inbound_dms",
    "link_clicks", "conversions", "unfollow_rate", "negative_sentiment",
}
WINDOWS = {"weekly", "monthly"}


# ── Canon parsing (pure) ─────────────────────────────────────────────────────
@dataclass
class CanonEntry:
    doc_type: str
    slug: str
    body: str
    embedding: list[float] = field(default_factory=list)


def _slugify(text: str) -> str:
    keep = [c.lower() if c.isalnum() else "_" for c in text.strip()]
    s = "".join(keep)
    while "__" in s:
        s = s.replace("__", "_")
    return s.strip("_")


def _split_front_matter(raw: str) -> tuple[dict, str]:
    if raw.startswith("---"):
        end = raw.find("\n---", 3)
        if end != -1:
            fm = yaml.safe_load(raw[3:end]) or {}
            body = raw[end + 4 :].lstrip("\n")
            return fm, body
    return {}, raw


def parse_canon_file(path: Path) -> list[CanonEntry]:
    fm, body = _split_front_matter(path.read_text())
    doc_type = fm.get("doc_type")
    if doc_type not in CANON_TYPES:
        raise ValueError(f"{path.name}: doc_type must be one of {sorted(CANON_TYPES)}, got {doc_type!r}")

    stem = path.stem
    if fm.get("split") == "heading":
        entries: list[CanonEntry] = []
        # Split on level-2 headings; ignore the leading H1/intro block.
        chunks = body.split("\n## ")
        for chunk in chunks[1:]:
            heading, _, rest = chunk.partition("\n")
            slug = f"{stem}.{_slugify(heading)}"
            text = f"## {heading}\n{rest}".strip()
            entries.append(CanonEntry(doc_type=doc_type, slug=slug, body=text))
        if not entries:
            raise ValueError(f"{path.name}: split=heading but no '## ' sections found")
        return entries

    slug = fm.get("slug") or stem
    return [CanonEntry(doc_type=doc_type, slug=slug, body=body.strip())]


def load_all_canon() -> list[CanonEntry]:
    files = sorted(p for p in CANON_DIR.glob("*.md"))
    if not files:
        raise SystemExit(f"no canon .md files in {CANON_DIR}")
    entries: list[CanonEntry] = []
    for f in files:
        entries.extend(parse_canon_file(f))
    # Embed in one batch.
    embedder = get_embedder()
    vectors = embedder.embed([e.body for e in entries])
    for e, v in zip(entries, vectors):
        e.embedding = v
    return entries


# ── Targets parsing (pure) ───────────────────────────────────────────────────
@dataclass
class TargetRow:
    platform: str | None
    metric: str
    target_value: float
    window_kind: str
    priority_weight: float
    is_guardrail: bool


def load_targets() -> tuple[int, list[TargetRow]]:
    path = CANON_DIR / "targets.yaml"
    doc = yaml.safe_load(path.read_text())
    version = int(doc.get("version", 1))
    rows: list[TargetRow] = []
    for i, t in enumerate(doc.get("targets", [])):
        platform = t.get("platform")
        if platform == "group":
            platform = None
        elif platform not in PLATFORMS:
            raise ValueError(f"targets[{i}]: platform must be 'group' or one of {sorted(PLATFORMS)}, got {platform!r}")
        metric = t.get("metric")
        if metric not in METRICS:
            raise ValueError(f"targets[{i}]: metric {metric!r} not in {sorted(METRICS)}")
        window = t.get("window")
        if window not in WINDOWS:
            raise ValueError(f"targets[{i}]: window {window!r} not in {sorted(WINDOWS)}")
        rows.append(TargetRow(
            platform=platform,
            metric=metric,
            target_value=float(t["target_value"]),
            window_kind=window,
            priority_weight=float(t.get("priority_weight", 1.0)),
            is_guardrail=bool(t.get("guardrail", False)),
        ))
    return version, rows


# ── DB writers (only run when not --dry-run) ─────────────────────────────────
def _brand_id(cur) -> str:
    cur.execute(
        "INSERT INTO brand (slug, name) VALUES (%s, %s) "
        "ON CONFLICT (slug) DO UPDATE SET name = EXCLUDED.name RETURNING id",
        (BRAND_SLUG, BRAND_NAME),
    )
    return cur.fetchone()[0]


def write_canon(cur, brand_id: str, entries: list[CanonEntry]) -> int:
    for e in entries:
        cur.execute(
            "UPDATE brand_canon SET active = false "
            "WHERE brand_id = %s AND doc_type = %s AND slug = %s AND active",
            (brand_id, e.doc_type, e.slug),
        )
        cur.execute(
            "SELECT COALESCE(MAX(version), 0) FROM brand_canon "
            "WHERE brand_id = %s AND doc_type = %s AND slug = %s",
            (brand_id, e.doc_type, e.slug),
        )
        next_version = cur.fetchone()[0] + 1
        cur.execute(
            "INSERT INTO brand_canon (brand_id, doc_type, slug, body, embedding, version, active) "
            "VALUES (%s, %s, %s, %s, %s::vector, %s, true)",
            (brand_id, e.doc_type, e.slug, e.body, to_pgvector(e.embedding), next_version),
        )
    return len(entries)


def write_targets(cur, brand_id: str, version: int, rows: list[TargetRow]) -> int:
    # targets.yaml is authoritative for the whole set: retire all active, insert fresh.
    cur.execute("UPDATE target SET active = false WHERE brand_id = %s AND active", (brand_id,))
    for r in rows:
        cur.execute(
            "INSERT INTO target "
            "(brand_id, platform, metric, target_value, window_kind, priority_weight, is_guardrail, version, active) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, true)",
            (brand_id, r.platform, r.metric, r.target_value, r.window_kind,
             r.priority_weight, r.is_guardrail, version),
        )
    return len(rows)


# ── Orchestration ────────────────────────────────────────────────────────────
def main() -> int:
    ap = argparse.ArgumentParser(description="Seed brand, canon, and targets.")
    ap.add_argument("--dry-run", action="store_true", help="parse/validate/embed only; no DB")
    ap.add_argument("--only", choices=["brand", "canon", "targets"], help="seed one section")
    args = ap.parse_args()

    do_canon = args.only in (None, "canon")
    do_targets = args.only in (None, "targets")

    # Pure phase — always runs, proves the pipeline.
    canon = load_all_canon() if do_canon else []
    tgt_version, targets = load_targets() if do_targets else (0, [])

    dim = len(canon[0].embedding) if canon else 0
    print("parsed:")
    if do_canon:
        by_type: dict[str, int] = {}
        for e in canon:
            by_type[e.doc_type] = by_type.get(e.doc_type, 0) + 1
        print(f"  canon rows : {len(canon)}  ({', '.join(f'{k}={v}' for k, v in sorted(by_type.items()))})")
        print(f"  embeddings : {len(canon)} vectors of dim {dim}")
        for e in canon:
            print(f"    - {e.doc_type:16} {e.slug}")
    if do_targets:
        guard = sum(1 for r in targets if r.is_guardrail)
        print(f"  targets    : {len(targets)} rows (v{tgt_version}, {guard} guardrail) "
              f"across {len({r.platform for r in targets})} scopes")

    if args.dry_run:
        print("\n[dry-run] validation passed; no database was touched.")
        return 0

    from conn import connect  # local import so --dry-run needs no driver

    with connect() as cx:
        with cx.cursor() as cur:
            bid = _brand_id(cur)
            print(f"\nbrand: {BRAND_SLUG} -> {bid}")
            if do_canon:
                n = write_canon(cur, bid, canon)
                print(f"canon: {n} active rows written")
            if do_targets:
                n = write_targets(cur, bid, tgt_version, targets)
                print(f"targets: {n} active rows written (v{tgt_version})")
        cx.commit()
    print("seed complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
