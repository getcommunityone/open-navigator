"""Land the ballot-location finder and validator files in bronze (#2110).

Reads what ``ingestion.ballot_locations.find`` and ``.validate`` wrote and lands it as typed rows, one scope at a time:

    data/cache/ballot_locations/candidates/<scope>.json  -> bronze.bronze_ballot_location_candidate
    data/cache/ballot_locations/validation/<scope>.json  -> bronze.bronze_ballot_location_validation

A rerun of ``find`` or ``validate`` rewrites a scope's file, so the loader replaces that scope's rows (DELETE for the
scopes in the files, then INSERT). Scopes with no file are left as they are. Nothing is fetched and nothing is
transformed beyond typing: recall, the chosen page and the jurisdiction match are built in dbt
(``ballot_measure_location``).

Grain:

* candidate: one row per (scope, url), with ``rank``, the scores and ``found_at``;
* validation: one row per (scope, measure_key), with ``matched``, the matching ``url`` and ``passage`` as evidence,
  plus the run's ``chosen_url`` (the page that named the most cases), ``passes_bar``, ``bar`` and ``checked_at``.

Usage:
    python -m ingestion.ballot_locations.load_bronze --dry-run
    python -m ingestion.ballot_locations.load_bronze
    python -m ingestion.ballot_locations.load_bronze --bootstrap   # create the empty tables only
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from collections.abc import Iterable, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from loguru import logger

from .find import OUT_DIR as CANDIDATES_DIR
from .validate import VALIDATION_DIR

CANDIDATE_TABLE = "bronze.bronze_ballot_location_candidate"
VALIDATION_TABLE = "bronze.bronze_ballot_location_validation"
_SCOPE = re.compile(r"^(?:state:[A-Z]{2}|county:[A-Z]{2}:.+)$")

CREATE_CANDIDATE_SQL = f"""
    CREATE TABLE IF NOT EXISTS {CANDIDATE_TABLE} (
        scope          TEXT NOT NULL,
        url            TEXT NOT NULL,
        rank           INTEGER NOT NULL,
        score          DOUBLE PRECISION,
        page_score     DOUBLE PRECISION,
        link_score     DOUBLE PRECISION,
        depth          INTEGER,
        found_at       TIMESTAMPTZ,
        source_file    TEXT,
        ingestion_date TIMESTAMPTZ DEFAULT NOW(),
        PRIMARY KEY (scope, url)
    )
"""

CREATE_VALIDATION_SQL = f"""
    CREATE TABLE IF NOT EXISTS {VALIDATION_TABLE} (
        scope          TEXT NOT NULL,
        measure_key    TEXT NOT NULL,
        title          TEXT,
        label          TEXT,
        election_year  INTEGER,
        matched        BOOLEAN NOT NULL,
        url            TEXT,
        how            TEXT,
        passage        TEXT,
        chosen_url     TEXT,
        passes_bar     BOOLEAN NOT NULL,
        bar            DOUBLE PRECISION,
        checked_at     TIMESTAMPTZ,
        source_file    TEXT,
        ingestion_date TIMESTAMPTZ DEFAULT NOW(),
        PRIMARY KEY (scope, measure_key)
    )
"""

INSERT_CANDIDATE_SQL = f"""
    INSERT INTO {CANDIDATE_TABLE} (scope, url, rank, score, page_score, link_score, depth, found_at, source_file)
    VALUES (:scope, :url, :rank, :score, :page_score, :link_score, :depth, :found_at, :source_file)
    ON CONFLICT (scope, url) DO NOTHING
"""

INSERT_VALIDATION_SQL = f"""
    INSERT INTO {VALIDATION_TABLE} (
        scope, measure_key, title, label, election_year, matched, url, how, passage,
        chosen_url, passes_bar, bar, checked_at, source_file
    ) VALUES (
        :scope, :measure_key, :title, :label, :election_year, :matched, :url, :how, :passage,
        :chosen_url, :passes_bar, :bar, :checked_at, :source_file
    )
    ON CONFLICT (scope, measure_key) DO NOTHING
"""


def _float(v: Any) -> float | None:
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


def _int(v: Any) -> int | None:
    try:
        return None if v is None or v == "" else int(v)
    except (TypeError, ValueError):
        return None


def _ts(v: Any) -> datetime | None:
    if not v:
        return None
    try:
        return datetime.fromisoformat(str(v))
    except ValueError:
        return None


def _text(v: Any) -> str | None:
    s = None if v is None else str(v).strip()
    return s or None


def _scope(v: Any, path: Path) -> str:
    s = str(v or "").strip()
    if not _SCOPE.match(s):
        raise ValueError(f"{path}: scope {s!r} is not state:XX or county:XX:<name>")
    return s


def candidate_rows(path: Path) -> list[dict[str, Any]]:
    """One row per candidate page in a ``find`` file; the first of a repeated URL wins."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise TypeError(f"{path}: a candidates file holds a JSON list")
    rows: dict[tuple[str, str], dict[str, Any]] = {}
    for c in sorted(data, key=lambda c: _int(c.get("rank")) or 0):
        url = _text(c.get("url"))
        if not url:
            continue
        scope = _scope(c.get("scope"), path)
        rows.setdefault(
            (scope, url),
            {
                "scope": scope,
                "url": url,
                "rank": _int(c.get("rank")) or 0,
                "score": _float(c.get("score")),
                "page_score": _float(c.get("page_score")),
                "link_score": _float(c.get("link_score")),
                "depth": _int(c.get("depth")),
                "found_at": _ts(c.get("found_at")),
                "source_file": path.name,
            },
        )
    return list(rows.values())


def validation_rows(path: Path) -> list[dict[str, Any]]:
    """One row per past measure in a ``validate`` file, carrying the run's chosen page and bar."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise TypeError(f"{path}: a validation file holds a JSON object")
    scope = _scope(data.get("scope"), path)
    run = {
        "chosen_url": _text(data.get("best_page")),
        "passes_bar": bool(data.get("passes_bar")),
        "bar": _float(data.get("bar")),
        "checked_at": _ts(data.get("validated_at")),
    }
    rows: dict[str, dict[str, Any]] = {}
    for r in data.get("results") or []:
        key = _text(r.get("key"))
        if not key:
            continue
        matched = bool(r.get("matched"))
        rows.setdefault(
            key,
            {
                "scope": scope,
                "measure_key": key,
                "title": _text(r.get("title")),
                "label": _text(r.get("label")),
                "election_year": _int(r.get("year")),
                "matched": matched,
                "url": _text(r.get("url")) if matched else None,
                "how": _text(r.get("how")),
                "passage": _text(r.get("passage")),
                **run,
                "source_file": path.name,
            },
        )
    return list(rows.values())


def read_dir(directory: Path, reader: Any) -> tuple[list[str], list[dict[str, Any]]]:
    """Every ``*.json`` in ``directory`` through ``reader``: (scopes found, rows). A missing directory is empty."""
    if not directory.is_dir():
        return [], []
    scopes: list[str] = []
    rows: list[dict[str, Any]] = []
    for path in sorted(directory.glob("*.json")):
        got = reader(path)
        rows.extend(got)
        scopes.extend(sorted({r["scope"] for r in got}))
    return sorted(set(scopes)), rows


async def _replace(session: Any, table: str, create_sql: str, insert_sql: str, scopes: Iterable[str],
                   rows: Sequence[dict[str, Any]]) -> int:
    from sqlalchemy import text

    await session.execute(text("CREATE SCHEMA IF NOT EXISTS bronze"))
    await session.execute(text(create_sql))
    scopes = list(scopes)
    if scopes:
        await session.execute(text(f"DELETE FROM {table} WHERE scope = ANY(:scopes)"), {"scopes": scopes})
    if rows:
        await session.execute(text(insert_sql), list(rows))
    logger.success("{}: {:,} rows for {} scope(s)", table, len(rows), len(scopes))
    return len(rows)


async def load(candidates_dir: Path, validation_dir: Path, *, bootstrap: bool = False) -> int:
    from core_lib.db import async_session

    c_scopes, c_rows = ([], []) if bootstrap else read_dir(candidates_dir, candidate_rows)
    v_scopes, v_rows = ([], []) if bootstrap else read_dir(validation_dir, validation_rows)
    async with async_session() as session:
        n = await _replace(session, CANDIDATE_TABLE, CREATE_CANDIDATE_SQL, INSERT_CANDIDATE_SQL, c_scopes, c_rows)
        n += await _replace(session, VALIDATION_TABLE, CREATE_VALIDATION_SQL, INSERT_VALIDATION_SQL, v_scopes, v_rows)
    return n


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Land ballot-location candidates and validations in bronze (#2110)")
    ap.add_argument("--candidates-dir", type=Path, default=CANDIDATES_DIR)
    ap.add_argument("--validation-dir", type=Path, default=VALIDATION_DIR)
    ap.add_argument("--dry-run", action="store_true", help="read and count the files; write nothing")
    ap.add_argument("--bootstrap", action="store_true", help="create the empty bronze tables and exit")
    args = ap.parse_args(argv)
    if args.dry_run:
        c_scopes, c_rows = read_dir(args.candidates_dir, candidate_rows)
        v_scopes, v_rows = read_dir(args.validation_dir, validation_rows)
        print(f"candidates: {len(c_rows)} rows in {len(c_scopes)} scope(s)")
        print(f"validation: {len(v_rows)} rows in {len(v_scopes)} scope(s)")
        return 0
    asyncio.run(load(args.candidates_dir, args.validation_dir, bootstrap=args.bootstrap))
    return 0


if __name__ == "__main__":
    sys.exit(main())
