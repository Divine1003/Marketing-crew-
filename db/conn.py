"""db/conn.py — single place that knows how to reach Postgres.

Reads a DSN from the environment so nothing downstream hardcodes credentials.
Either set DATABASE_URL, or the discrete PG* vars (DATABASE_URL wins).

    DATABASE_URL=postgresql://user:pass@host:5432/plural_crew
    # or
    PGHOST=localhost PGPORT=5432 PGUSER=crew PGPASSWORD=... PGDATABASE=plural_crew

Driver: psycopg (v3). Install with:  pip install "psycopg[binary]"
"""
from __future__ import annotations

import os


def dsn() -> str:
    """Return a libpq connection string from the environment."""
    url = os.environ.get("DATABASE_URL")
    if url:
        return url
    host = os.environ.get("PGHOST", "localhost")
    port = os.environ.get("PGPORT", "5432")
    user = os.environ.get("PGUSER", "postgres")
    password = os.environ.get("PGPASSWORD", "")
    database = os.environ.get("PGDATABASE", "plural_crew")
    parts = [f"host={host}", f"port={port}", f"user={user}", f"dbname={database}"]
    if password:
        parts.append(f"password={password}")
    return " ".join(parts)


def connect():
    """Open a psycopg connection. Imported lazily so --dry-run paths and
    offline tooling don't require the driver to be installed."""
    try:
        import psycopg  # noqa: PLC0415
    except ModuleNotFoundError as e:  # pragma: no cover
        raise SystemExit(
            'psycopg is not installed. Run:  pip install "psycopg[binary]"'
        ) from e
    return psycopg.connect(dsn())
