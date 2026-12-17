"""#4179: a typo is corrected from the word list, and a correctly spelled word is never changed."""

from __future__ import annotations

import asyncio
from pathlib import Path

import asyncpg
import pytest

from api.routes import search_postgres

pytestmark = pytest.mark.db

MACRO = Path(__file__).resolve().parents[2] / "dbt_project" / "macros" / "publish_public_serving.sql"

SETUP = """
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE TEMP TABLE event_document_lexicon (word text primary key, document_count int, occurrence_count int);
INSERT INTO event_document_lexicon VALUES
    ('walt', 900, 1000), ('maddox', 680, 900), ('maddock', 57, 60), ('center', 5000, 9000), ('centerst', 3, 3),
    ('zone', 4000, 8000);
"""


def _correct(dsn: str, *queries: str) -> list[str | None]:
    async def go():
        conn = await asyncpg.connect(dsn)
        try:
            await conn.execute(SETUP)
            return [await search_postgres._suggest_corrected_query(conn, q) for q in queries]
        finally:
            await conn.close()

    return asyncio.run(go())


def test_a_typo_is_corrected_and_real_words_are_kept(seeded_db):
    assert _correct(seeded_db, "walt madddox", "walt maddox", "centers", "zoning", "madddox centers") == [
        "walt maddox",
        None,
        None,
        None,
        "maddox centers",
    ]


def test_the_word_list_is_published():
    served = MACRO.read_text().split("set served = [", 1)[1].split("]", 1)[0]
    assert "'event_document_lexicon'" in served
