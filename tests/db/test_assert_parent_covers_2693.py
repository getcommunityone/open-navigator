"""#2693: assert_parent_covers stops a child model when its FK parent is missing keys the seed already has."""
from __future__ import annotations

import re
from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MACRO_SQL = REPO_ROOT / "dbt_project/macros/assert_parent_covers.sql"


def _guard() -> str:
    raw = re.sub(r"\{#.*?#\}", "", MACRO_SQL.read_text(encoding="utf-8"), flags=re.DOTALL)
    env = jinja2.Environment()
    module = env.from_string(raw).module
    return str(
        module.assert_parent_covers(
            "tmp_category", "topic_id", "tmp_curated_topics", "topic_id", "dbt run --selector topic_legislation"
        )
    )


SETUP = """
CREATE TEMP TABLE tmp_curated_topics (topic_id integer);
INSERT INTO tmp_curated_topics VALUES (100005), (100144);
CREATE TEMP TABLE tmp_category (topic_id integer, category text);
INSERT INTO tmp_category VALUES (100005, 'restrict'), (100005, 'other');
"""


@pytest.mark.db
def test_guard_names_the_missing_topic_and_the_fix(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(SETUP)
            with pytest.raises(psycopg2.errors.RaiseException) as err:
                cur.execute(_guard())
            assert "100144" in str(err.value)
            assert "100005" not in str(err.value)
            assert "dbt run --selector topic_legislation" in str(err.value)
    finally:
        conn.close()


@pytest.mark.db
def test_guard_passes_when_every_topic_is_covered(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(SETUP)
            cur.execute("INSERT INTO tmp_category VALUES (100144, 'other')")
            cur.execute(_guard())
    finally:
        conn.close()
