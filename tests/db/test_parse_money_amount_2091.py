"""#2091: dollar amounts with cents keep their decimal point.

Renders and executes the real dbt macros and singular test:
- ``dbt_project/macros/parse_money_amount.sql`` (``financial_items[].amount`` in ``bronze_financial_items_from_ai``)
- ``dbt_project/macros/interestingness.sql`` (``civic_cents_inflated_amount``, the ``int_civic__item_signals`` guard)
- ``dbt_project/tests/assert_parse_money_amount_known_answers.sql``

The old cast stripped every comma before casting, so a decimal comma (``258,559,25``) became 25,855,925: exactly
the six inflated amounts the audit found.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
PARSE_MACRO_SQL = REPO_ROOT / "dbt_project/macros/parse_money_amount.sql"
CIVIC_MACRO_SQL = REPO_ROOT / "dbt_project/macros/interestingness.sql"
KNOWN_ANSWERS_SQL = (
    REPO_ROOT / "dbt_project/tests/assert_parse_money_amount_known_answers.sql"
)

# (amount text the AI wrote, what the old cast stored, what parse_money_amount gives) for the six #2091 decisions.
CASES_2091 = [
    ("258,559,25", Decimal(25855925), Decimal("258559.25")),
    ("103,263,05", Decimal(10326305), Decimal("103263.05")),
    ("21,725,04", Decimal(2172504), Decimal("21725.04")),
    ("12,798,40", Decimal(1279840), Decimal("12798.40")),
    ("732,19", Decimal(73219), Decimal("732.19")),
    ("460,35", Decimal(46035), Decimal("460.35")),
]
OLD_CAST = (
    "case when regexp_replace(%(v)s, '[\\s$,]', '', 'g') ~ '^-?[0-9]+(\\.[0-9]+)?$' "
    "then regexp_replace(%(v)s, '[\\s$,]', '', 'g')::numeric end"
)


def _macros() -> tuple[jinja2.Environment, dict]:
    env = jinja2.Environment()
    ctx: dict = {"execute": False}
    ctx["parse_money_amount"] = (
        env.from_string(PARSE_MACRO_SQL.read_text(encoding="utf-8"))
        .make_module(ctx)
        .parse_money_amount
    )
    civic = env.from_string(CIVIC_MACRO_SQL.read_text(encoding="utf-8")).make_module(
        ctx
    )
    ctx["civic_cents_inflated_amount"] = civic.civic_cents_inflated_amount
    return env, ctx


@pytest.mark.db
def test_parse_money_amount_keeps_cents(seeded_db: str) -> None:
    """The six #2091 amounts reproduce under the old cast and parse to their stated figure under the macro."""
    _env, ctx = _macros()
    parse_sql = str(ctx["parse_money_amount"]("%(v)s"))
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            for text, old, new in CASES_2091:
                cur.execute(f"SELECT ({OLD_CAST}), {parse_sql}", {"v": text})
                assert cur.fetchone() == (old, new), text
    finally:
        conn.close()


@pytest.mark.db
def test_known_answers_singular_test_passes(seeded_db: str) -> None:
    """assert_parse_money_amount_known_answers returns zero failing rows."""
    env, ctx = _macros()
    sql = env.from_string(KNOWN_ANSWERS_SQL.read_text(encoding="utf-8")).render(**ctx)
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
            assert cur.fetchall() == []
    finally:
        conn.close()
