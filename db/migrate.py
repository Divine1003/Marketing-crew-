#!/usr/bin/env python3
"""db/migrate.py — minimal forward-only migration runner.

Applies every db/migrations/NNNN_*.sql in lexical order inside one transaction
each, recording applied filenames in a schema_migration table so re-runs are
idempotent. No down-migrations by design (greenfield; roll forward).

Usage:
    python db/migrate.py            # apply all pending migrations
    python db/migrate.py --status   # list applied vs pending, apply nothing
    python db/migrate.py --dry-run  # print the plan, touch no database
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MIGRATIONS_DIR = HERE / "migrations"

BOOTSTRAP = """
CREATE TABLE IF NOT EXISTS schema_migration (
    filename     text PRIMARY KEY,
    checksum     text NOT NULL,
    applied_at   timestamptz NOT NULL DEFAULT now()
);
"""


def discover() -> list[Path]:
    files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    if not files:
        sys.exit(f"No migrations found in {MIGRATIONS_DIR}")
    return files


def checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def dry_run() -> int:
    print("migration plan (dry-run, no DB connection):")
    for f in discover():
        print(f"  would apply  {f.name}  sha256:{checksum(f)}")
    return 0


def run(status_only: bool) -> int:
    from conn import connect  # local import so --dry-run needs no driver

    files = discover()
    with connect() as cx:
        with cx.cursor() as cur:
            cur.execute(BOOTSTRAP)
            cur.execute("SELECT filename, checksum FROM schema_migration")
            applied = dict(cur.fetchall())
        cx.commit()

        pending = []
        for f in files:
            cs = checksum(f)
            if f.name in applied:
                if applied[f.name] != cs:
                    sys.exit(
                        f"CHECKSUM MISMATCH: {f.name} changed after being applied "
                        f"(db={applied[f.name]} disk={cs}). Migrations are immutable; "
                        f"add a new migration instead of editing an applied one."
                    )
                print(f"  ok      {f.name} (already applied)")
            else:
                pending.append((f, cs))

        if status_only:
            for f, _ in pending:
                print(f"  pending {f.name}")
            print(f"\n{len(applied)} applied, {len(pending)} pending")
            return 0

        for f, cs in pending:
            print(f"  apply   {f.name} ...", end=" ", flush=True)
            with cx.cursor() as cur:
                cur.execute(f.read_text())
                cur.execute(
                    "INSERT INTO schema_migration (filename, checksum) VALUES (%s, %s)",
                    (f.name, cs),
                )
            cx.commit()
            print("done")

        if not pending:
            print("nothing to do — schema is up to date")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Apply ledger migrations.")
    ap.add_argument("--status", action="store_true", help="show applied/pending, apply nothing")
    ap.add_argument("--dry-run", action="store_true", help="print plan, no DB connection")
    args = ap.parse_args()
    if args.dry_run:
        return dry_run()
    return run(status_only=args.status)


if __name__ == "__main__":
    raise SystemExit(main())
