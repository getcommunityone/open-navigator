"""Organizations named in ballot measures -> bronze.bronze_organizations_from_ballot_measures (#1090).

    python -m ingestion.organizations.from_ballot_measures --state AL --dry-run

Reads ``staging.stg_ballotpedia__measure`` (title, summary), election years 2025-2026.
Dry run is the default and makes no LLM call.
"""

from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence

from loguru import logger
from sqlalchemy import text

from ingestion.organizations import _common as c

TABLE = "bronze_organizations_from_ballot_measures"
KEY_COL = "measure_id"

# state_code is resolved in int_ballotpedia__measure_resolved, not in the staging view.
SCOPE_SQL = """
SELECT m.measure_id, r.state_code, m.measure_title, m.summary_text
FROM staging.stg_ballotpedia__measure m
LEFT JOIN intermediate.int_ballotpedia__measure_resolved r USING (measure_id)
WHERE m.election_year IN ('2025', '2026')
  AND (:state IS NULL OR r.state_code = :state)
"""


def build_source_text(measure: Mapping) -> str:
    parts = [measure.get("measure_title"), measure.get("summary_text")]
    return "\n".join(str(p).strip() for p in parts if p and str(p).strip())


def extract_rows(
    measure: Mapping, extractor: c.Extractor, model_name: str | None = None
) -> list[c.OrgRow]:
    return c.build_rows(
        str(measure["measure_id"]),
        build_source_text(measure),
        measure.get("state_code"),
        extractor,
        model_name,
    )


def fetch_records(state: str | None) -> list[dict]:
    from core_lib.db.session import sync_session

    with sync_session() as s:
        return [dict(r._mapping) for r in s.execute(text(SCOPE_SQL), {"state": state})]


def write_rows(rows: Sequence[c.OrgRow]) -> None:
    from core_lib.db.session import sync_session

    with sync_session() as s:
        s.execute(text(c.create_table_sql(TABLE, KEY_COL)))
        for r in rows:
            s.execute(text(c.upsert_sql(TABLE, KEY_COL)), c.row_params(r, KEY_COL))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    c.add_cli_args(p)
    args = p.parse_args(argv)
    paid = c.check_paid_gate(args)
    state = args.state.upper() if args.state else None
    records = fetch_records(state)
    tokens = c.estimate_tokens(build_source_text(r) for r in records)
    logger.info(
        "measures in scope: {:,} (state={}), ~{:,} input tokens",
        len(records),
        state or "all",
        tokens,
    )
    if not paid:
        logger.success("dry run: no LLM call, nothing written")
        return 0
    rows = [row for r in records for row in extract_rows(r, c.default_llm_extractor)]
    write_rows(rows)
    logger.success("wrote {:,} rows", len(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
