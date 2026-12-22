"""Hand-curated organization spellings for exact-name search (#4366 slice 2).

Pure Python tests: no warehouse required.
"""

from __future__ import annotations

import asyncio
import csv
from pathlib import Path
from typing import Any

import pytest

from api.routes import search, search_postgres

SEED_PATH = Path(__file__).resolve().parents[1] / "dbt_project" / "seeds" / "organization_spelling.csv"
EXPECTED_DENTAQUEST = '"dentaquest" or "denta quest" or "dentiquest" or "dental quest"'


class _Conn:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql, *params):
        self.calls.append((sql, params))
        return []

    async def fetchval(self, sql, *params):
        self.calls.append((sql, params))
        return 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    async def execute(self, *a):
        return None

    def acquire(self):
        return self

    transaction = acquire


@pytest.fixture
def conn(monkeypatch):
    c = _Conn()

    async def pool():
        return c

    async def nothing(*a, **k):
        return None

    monkeypatch.setattr(search_postgres, "get_db_pool", pool)
    monkeypatch.setattr("api.privacy_redaction.ensure_officials", nothing)
    monkeypatch.setattr("api.routes.news.ensure_place_names", nothing)
    monkeypatch.setattr(search, "_count_cache", {})
    monkeypatch.setattr(search, "_count_cache_ttl", {})
    return c


LEGS = {
    "meetings": (search_postgres.search_events_pg, search.count_events),
    "documents": (search_postgres.search_documents_pg, search.count_documents),
    "meeting_documents": (search_postgres.search_meeting_documents_pg, search.count_meeting_documents),
}


def test_seed_csv_matches_contract_and_has_evidence_urls() -> None:
    with SEED_PATH.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == ["organization_key", "spelling", "evidence_url"]
        rows = list(reader)
    assert len(rows) >= 3
    seen: set[tuple[str, str]] = set()
    for row in rows:
        key = row["organization_key"].strip()
        spelling = row["spelling"].strip()
        url = row["evidence_url"].strip()
        assert key and spelling
        assert url.startswith("https://"), f"evidence_url must be https://, got {url!r}"
        pk = (key, spelling)
        assert pk not in seen, f"duplicate primary key {pk}"
        seen.add(pk)


@pytest.mark.parametrize(
    "query",
    [
        '"dentaquest"',
        '"DentaQuest"',
        '"denta quest"',
        '"dentiquest"',
        '"dental quest"',
    ],
)
def test_known_spellings_expand_to_same_phrase_group(query: str) -> None:
    assert search_postgres.expand_phrase_spellings(query) == EXPECTED_DENTAQUEST


@pytest.mark.parametrize(
    "query",
    [
        "dentaquest",
        '"dentaquest" medicaid',
        '"delta dental"',
        '"American Dental Association"',
        '"Pew Charitable Trusts"',
        '"CareJourney"',
        '"ADA"',
        '"Metopio"',
        '"Arcadia Analytics"',
    ],
)
def test_unquoted_multipart_and_unseeded_queries_stay_unchanged(query: str) -> None:
    assert search_postgres.expand_phrase_spellings(query) == query


@pytest.mark.parametrize("kind", sorted(LEGS))
@pytest.mark.parametrize("which", [0, 1], ids=["rows", "count"])
def test_all_search_and_count_legs_pass_expanded_spellings(conn, kind, which) -> None:
    asyncio.run(LEGS[kind][which](query='"dental quest"', state="CA"))
    sql = "\n".join(s for s, _ in conn.calls)
    assert "websearch_to_tsquery('english'" in sql
    all_params = [p for _, ps in conn.calls for p in ps if isinstance(p, str)]
    assert EXPECTED_DENTAQUEST in all_params
    likes = [p for p in all_params if p.startswith("%")]
    assert all(" or " not in p for p in likes)


def test_rows_without_evidence_url_are_ignored(monkeypatch, tmp_path: Path) -> None:
    seed = tmp_path / "organization_spelling.csv"
    seed.write_text(
        "organization_key,spelling,evidence_url\n"
        "exampleorg,example org,\n"
        "exampleorg,ex org,https://example.org/meeting/1\n",
        encoding="utf-8",
    )
    search_postgres._organization_spelling_groups.cache_clear()
    monkeypatch.setattr(search_postgres, "_ORG_SPELLING_SEED", seed)
    try:
        assert search_postgres.expand_phrase_spellings('"exampleorg"') == '"exampleorg" or "ex org"'
        assert search_postgres.expand_phrase_spellings('"example org"') == '"example org"'
    finally:
        search_postgres._organization_spelling_groups.cache_clear()
