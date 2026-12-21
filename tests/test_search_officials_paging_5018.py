"""Tests for officials and people search pagination (#5018)."""

import inspect

import pytest

from api.routes.search_postgres import search_officials_pg, search_persons_pg


def test_search_officials_and_persons_accept_offset() -> None:
    assert "offset" in inspect.signature(search_officials_pg).parameters
    assert "offset" in inspect.signature(search_persons_pg).parameters


@pytest.mark.asyncio
async def test_search_officials_pg_offset_advances_page() -> None:
    """Page 2 (offset=3) must not repeat page 1 (offset=0) when >3 rows match."""
    page1 = await search_officials_pg(query=None, state="AL", city="Tuscaloosa", limit=3, offset=0)
    page2 = await search_officials_pg(query=None, state="AL", city="Tuscaloosa", limit=3, offset=3)
    if len(page1) < 3 or not page2:
        pytest.skip("Database has fewer than 4 Tuscaloosa officials")
    ids1 = {r.metadata["id"] for r in page1}
    ids2 = {r.metadata["id"] for r in page2}
    assert ids1.isdisjoint(ids2), f"page 2 repeated page 1 rows: {ids1 & ids2}"
