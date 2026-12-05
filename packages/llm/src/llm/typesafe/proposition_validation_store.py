"""Load the #1792 known-answer results into ``bronze.bronze_proposition_validation`` (#1985).

``llm.typesafe.validate_propositions`` writes one results file per topic,
``data/cache/proposition_validation/<topic_slug>.json`` (schema_version 1). dbt can't read files, so this copies
each (proposition, axis) result into bronze, where ``stg_jev__proposition_validation`` types it and
``proposition_place_summary`` reads ``validation_passed`` for its publish rule (design v4 section 3).

Nothing is computed here: every value comes from the results file as written. A file with a schema_version this
loader doesn't know is refused. Re-loading the same file is a no-op upsert on (proposition_slug, axis,
question_version, generated_at).

Usage::

    python -m llm.typesafe.proposition_validation_store --dry-run
    python -m llm.typesafe.proposition_validation_store --dir data/cache/proposition_validation
"""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from loguru import logger

TABLE = "bronze.bronze_proposition_validation"
SCHEMA_VERSIONS = frozenset({1})
DEFAULT_DIR = Path("data/cache/proposition_validation")

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    proposition_slug         text NOT NULL,
    axis                     text NOT NULL,
    question_version         text NOT NULL,
    generated_at             timestamptz NOT NULL,
    topic_slug               text NOT NULL,
    question_version_current boolean NOT NULL,
    model                    text,
    n                        integer,
    directional              integer,
    negatives                integer,
    correct                  integer,
    accuracy                 double precision,
    false_directional        integer,
    counts_ok                boolean,
    written_passed           boolean,
    consistency              jsonb,
    consistency_passed       boolean,
    validation_passed        boolean NOT NULL,
    failures                 jsonb,
    source_file              text NOT NULL,
    loaded_at                timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (proposition_slug, axis, question_version, generated_at)
)
"""

COLUMNS = (
    "proposition_slug",
    "axis",
    "question_version",
    "generated_at",
    "topic_slug",
    "question_version_current",
    "model",
    "n",
    "directional",
    "negatives",
    "correct",
    "accuracy",
    "false_directional",
    "counts_ok",
    "written_passed",
    "consistency",
    "consistency_passed",
    "validation_passed",
    "failures",
    "source_file",
)

UPSERT_SQL = f"""
INSERT INTO {TABLE} ({", ".join(COLUMNS)})
VALUES ({", ".join(f"%({c})s" for c in COLUMNS)})
ON CONFLICT (proposition_slug, axis, question_version, generated_at) DO NOTHING
"""


class UnknownSchema(ValueError):
    """A results file with a schema_version this loader doesn't know."""


def rows_from_result(
    result: Mapping[str, Any], source_file: str
) -> list[dict[str, Any]]:
    """One row per (proposition, axis) in a results file, values as written."""
    version = result.get("schema_version")
    if version not in SCHEMA_VERSIONS:
        raise UnknownSchema(
            f"{source_file}: schema_version {version!r} is not one of {sorted(SCHEMA_VERSIONS)}"
        )
    rows: list[dict[str, Any]] = []
    for slug, prop in (result.get("propositions") or {}).items():
        for axis, a in (prop.get("axes") or {}).items():
            rows.append(
                {
                    "proposition_slug": slug,
                    "axis": axis,
                    "question_version": prop["question_version"],
                    "generated_at": result["generated_at"],
                    "topic_slug": result["topic"],
                    "question_version_current": bool(
                        prop.get("question_version_current")
                    ),
                    "model": result.get("model"),
                    "n": a.get("n"),
                    "directional": a.get("directional"),
                    "negatives": a.get("negatives"),
                    "correct": a.get("correct"),
                    "accuracy": a.get("accuracy"),
                    "false_directional": a.get("false_directional"),
                    "counts_ok": a.get("counts_ok"),
                    "written_passed": a.get("written_passed"),
                    "consistency": json.dumps(a.get("consistency") or {}),
                    "consistency_passed": a.get("consistency_passed"),
                    "validation_passed": bool(a.get("validation_passed")),
                    "failures": json.dumps(a.get("failures") or []),
                    "source_file": source_file,
                }
            )
    return rows


def read_dir(directory: Path) -> Iterable[tuple[Path, dict[str, Any]]]:
    for path in sorted(directory.glob("*.json")):
        yield path, json.loads(path.read_text(encoding="utf-8"))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Load #1792 proposition validation results into bronze (#1985)"
    )
    p.add_argument(
        "--dir",
        default=str(DEFAULT_DIR),
        help="folder of <topic_slug>.json results files",
    )
    p.add_argument(
        "--dry-run", action="store_true", help="read and count; write nothing"
    )
    p.add_argument("--database-url", default=os.environ.get("DATABASE_URL", ""))
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    directory = Path(args.dir)
    rows: list[dict[str, Any]] = []
    for path, result in read_dir(directory):
        try:
            rows.extend(rows_from_result(result, path.name))
        except UnknownSchema as exc:
            logger.error("{}", exc)
            return 2
    passed = sum(1 for r in rows if r["validation_passed"])
    logger.info(
        "{:,} (proposition, axis) results in {}; {:,} passed",
        len(rows),
        directory,
        passed,
    )
    if args.dry_run or not rows:
        logger.info("nothing written" + (" (dry run)" if args.dry_run else ""))
        return 0
    import psycopg2

    conn = psycopg2.connect(args.database_url)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            n = 0
            for row in rows:
                cur.execute(UPSERT_SQL, row)
                n += cur.rowcount
        logger.success("loaded {:,} new rows into {}", n, TABLE)
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
