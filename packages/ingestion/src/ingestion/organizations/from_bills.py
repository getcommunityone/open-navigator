"""Organizations named in bills -> bronze.bronze_organizations_from_bills (#1090).

    python -m ingestion.organizations.from_bills --state AL --dry-run

Bills hold title, subject and latest action only (no full text). Dry run is the default and
makes no LLM call. Scope is approximate: bills a meeting references (``event_bill``, matched on
state + identifier) plus bills of 2025 or later in states that have such meetings.
"""

from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence

from loguru import logger
from sqlalchemy import text

from ingestion.organizations import _common as c

TABLE = "bronze_organizations_from_bills"
KEY_COL = "bill_uid"

SCOPE_SQL = """
SELECT b.bill_uid, b.state_code, b.title, b.subject, b.latest_action_description
FROM public.bills b
WHERE (:state IS NULL OR b.state_code = :state)
  AND (
    b.year >= 2025 AND b.state_code IN (SELECT DISTINCT state_code FROM public.event_bill WHERE state_code IS NOT NULL)
    OR EXISTS (SELECT 1 FROM public.event_bill eb
               WHERE eb.state_code = b.state_code AND eb.official_number = b.identifier)
  )
"""


def build_source_text(bill: Mapping) -> str:
    """Title + subject + latest action, one per line, skipping empties."""
    subject = bill.get("subject")
    if isinstance(subject, (list, tuple)):
        subject = "; ".join(str(s) for s in subject if s)
    parts = [bill.get("title"), subject, bill.get("latest_action_description")]
    return "\n".join(str(p).strip() for p in parts if p and str(p).strip())


def extract_rows(
    bill: Mapping, extractor: c.Extractor, model_name: str | None = None
) -> list[c.OrgRow]:
    return c.build_rows(
        str(bill["bill_uid"]),
        build_source_text(bill),
        bill.get("state_code"),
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
        "bills in scope: {:,} (state={}), ~{:,} input tokens",
        len(records),
        state or "all",
        tokens,
    )
    if not paid:
        logger.success("dry run: no LLM call, nothing written")
        return 0
    extractor = c.default_llm_extractor
    rows = [row for r in records for row in extract_rows(r, extractor)]
    write_rows(rows)
    logger.success("wrote {:,} rows", len(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
