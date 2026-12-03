"""Load OSF LEDB candidates into ``bronze.bronze_persons_osf_ledb`` (#1655).

Source: the OSF Local Elections Database replication file
``data/cache/osf/osf/Replication/ledb_candidatelevel.rds`` (or the ``.csv`` twin),
one row per (candidate, contest, year): 126,599 rows, about 77,853 candidates.

Privacy (AGENTS.md "Privacy and data ethics"): the file carries *imputed* race, gender
and party estimates and a donor-based ideology score for every person. Those columns
are excluded by an explicit allowlist and never written. Only names, place, office,
contest, year, votes, winner/incumbent flags and the Ballotpedia link are kept, which
covers everything ``stg_osf_ledb__person`` and ``mdm_person_source_link`` read.

Re-runs are idempotent: each row carries ``row_key`` (sha256 of its kept values) with a
unique index, and inserts use ``ON CONFLICT DO NOTHING``.

Usage::

    python -m ingestion.osf.ledb_persons --dry-run
    python -m ingestion.osf.ledb_persons
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

from loguru import logger

DEFAULT_RDS = Path("data/cache/osf/osf/Replication/ledb_candidatelevel.rds")
TABLE = "bronze.bronze_persons_osf_ledb"

# Kept, in table order. Anything not listed here is never written.
KEPT_COLUMNS: tuple[str, ...] = (
    "ledb_candid",
    "full_name",
    "firstname",
    "lastname",
    "fips",
    "geo_name",
    "state_abb",
    "office_consolidated",
    "year",
    "month",
    "district",
    "contest",
    "votes",
    "vote_share",
    "n_winners",
    "winner",
    "incumbent",
    "ballotpedia_url",
)

# Present in the source, deliberately excluded (imputed sensitive traits / ideology).
EXCLUDED_SENSITIVE: frozenset[str] = frozenset(
    {
        "prob_democrat",
        "prob_republican",
        "pid_est",
        "prob_female",
        "prob_male",
        "gender_est",
        "prob_black",
        "prob_white",
        "prob_hispanic",
        "prob_asian",
        "prob_other",
        "race_est",
        "contributor.cfscore",
        "bonica.cid",
    }
)

_DDL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    ledb_candid         DOUBLE PRECISION,
    full_name           TEXT,
    firstname           TEXT,
    lastname            TEXT,
    fips                TEXT,
    geo_name            TEXT,
    state_abb           TEXT,
    office_consolidated TEXT,
    year                INTEGER,
    month               INTEGER,
    district            TEXT,
    contest             TEXT,
    votes               DOUBLE PRECISION,
    vote_share          DOUBLE PRECISION,
    n_winners           DOUBLE PRECISION,
    winner              TEXT,
    incumbent           TEXT,
    ballotpedia_url     TEXT,
    row_key             TEXT NOT NULL,
    loaded_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_bronze_persons_osf_ledb_row_key ON {TABLE} (row_key);
CREATE INDEX IF NOT EXISTS idx_bronze_persons_osf_ledb_candid ON {TABLE} (ledb_candid);
COMMENT ON TABLE {TABLE} IS
  'OSF Local Elections Database, candidate level. Imputed race/gender/party and ideology '
  'columns are excluded on purpose (AGENTS.md privacy); see ingestion.osf.ledb_persons (#1655).';
"""

_INT_COLS = {"year", "month"}
_FLOAT_COLS = {"ledb_candid", "votes", "vote_share", "n_winners"}


def _clean(col: str, value: Any) -> Any:
    """Normalise one cell: NaN/blank -> None; ints/floats typed; everything else text."""
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    if isinstance(value, str) and not value.strip():
        return None
    if col in _INT_COLS:
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return None
    if col in _FLOAT_COLS:
        try:
            return float(value)
        except (TypeError, ValueError):
            return None
    return str(value).strip()


def shape_row(record: dict[str, Any]) -> dict[str, Any]:
    """Keep only allowlisted columns, typed, plus a stable ``row_key``."""
    row = {c: _clean(c, record.get(c)) for c in KEPT_COLUMNS}
    payload = json.dumps([row[c] for c in KEPT_COLUMNS], default=str, sort_keys=False)
    row["row_key"] = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return row


def read_records(path: Path) -> Iterator[dict[str, Any]]:
    """Yield source records as dicts from the .rds (pyreadr) or .csv twin."""
    if path.suffix.lower() == ".rds":
        import pyreadr  # optional dependency, only needed for .rds

        frame = next(iter(pyreadr.read_r(str(path)).values()))
    else:
        import pandas as pd

        frame = pd.read_csv(path, low_memory=False)
    unknown = set(frame.columns) - set(KEPT_COLUMNS) - EXCLUDED_SENSITIVE
    if unknown:
        logger.warning("Ignoring unexpected source columns (not written): {}", sorted(unknown))
    yield from frame.to_dict(orient="records")


def shape_all(records: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    return [shape_row(r) for r in records]


def _database_url() -> str:
    for var in ("OPEN_NAVIGATOR_DATABASE_URL", "NEON_DATABASE_URL_DEV"):
        val = (os.getenv(var) or "").strip()
        if val:
            return val.replace("postgres://", "postgresql://", 1)
    raise SystemExit("Set OPEN_NAVIGATOR_DATABASE_URL or NEON_DATABASE_URL_DEV (dev/local only).")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--file", type=Path, default=DEFAULT_RDS)
    p.add_argument("--dry-run", action="store_true", help="Read and shape; write nothing")
    args = p.parse_args(argv)

    path = args.file if args.file.exists() else args.file.with_suffix(".csv")
    rows = shape_all(read_records(path))
    logger.info("Shaped {:,} rows from {} ({} kept columns)", len(rows), path, len(KEPT_COLUMNS))
    if args.dry_run:
        return 0

    import psycopg2
    from psycopg2.extras import execute_values

    cols = (*KEPT_COLUMNS, "row_key")
    sql = f"INSERT INTO {TABLE} ({', '.join(cols)}) VALUES %s ON CONFLICT (row_key) DO NOTHING"
    with psycopg2.connect(_database_url()) as conn, conn.cursor() as cur:
        cur.execute(_DDL)
        before = _count(cur)
        execute_values(cur, sql, [tuple(r[c] for c in cols) for r in rows], page_size=5000)
        after = _count(cur)
    logger.success("{}: {:,} -> {:,} rows ({:,} inserted)", TABLE, before, after, after - before)
    return 0


def _count(cur) -> int:
    cur.execute(f"SELECT count(*) FROM {TABLE}")
    return int(cur.fetchone()[0])


if __name__ == "__main__":
    raise SystemExit(main())
