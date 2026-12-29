"""#5551: local legislation goes through the privacy filter on its own page and in search. Every name and address is made up."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import Any

import pytest

from api.routes import event_bills, search_postgres

ROW: dict[str, Any] = {
    "event_bill_id": "b-1", "official_number": "2026-14",
    "title": "Special exception for the home of Dana Quillfeather at 4127 Elmwood Drive",
    "leg_type": "resolution", "status": "pending", "relevance": "Dana Quillfeather asked to rent out the house.",
    "jurisdiction_name": "Exampleton", "jurisdiction_type": "city", "state": "Alabama", "state_code": "AL",
    "city": "Exampleton", "c1_event_id": "c-1", "analysis_id": None, "source_ai_model": None, "extracted_at": None,
}


class _Conn:
    async def fetchrow(self, _sql: str, *_args: Any) -> dict[str, Any]:
        return {**ROW, "meeting_name": "City Council", "meeting_date": "2026-10-13", "meeting_video_id": None}

    async def fetch(self, sql: str, *_args: Any) -> list[dict[str, Any]]:
        return [dict(ROW)] if "FROM event_bill" in sql else []


class _Pool:
    @asynccontextmanager
    async def acquire(self):
        yield _Conn()


@pytest.fixture(autouse=True)
def _fake_warehouse(monkeypatch):
    async def pool():
        return _Pool()

    async def loaded() -> None:
        return None

    monkeypatch.setattr(event_bills, "get_db_pool", pool)
    monkeypatch.setattr(search_postgres, "get_db_pool", pool)
    monkeypatch.setattr("api.privacy_redaction.ensure_officials", loaded)


def _is_filtered(text: str) -> None:
    assert "Quillfeather" not in text and "Elmwood" not in text and "4127" not in text
    assert "Dana Q." in text and "(address removed)" in text


def test_the_legislation_page_is_filtered() -> None:
    page = asyncio.run(event_bills.get_bill_reference("b-1"))
    _is_filtered(page.model_dump_json())
    assert page.title == "Special exception for the home of Dana Q. at (address removed)"


def test_the_search_result_is_filtered_before_its_title_is_cut() -> None:
    results = asyncio.run(search_postgres.search_bills_pg("special exception"))
    assert results, "no local legislation came back"
    _is_filtered(f"{results[0].title} {results[0].description} {results[0].metadata}")
