"""#552: search returns passages of a company-hosted meeting's own recording.

The DB layer is mocked: these tests check the SQL sent and how rows become results.
"""

from __future__ import annotations

import asyncio
import datetime as dt
from pathlib import Path

import asyncpg

from api.routes import search_postgres


class _Conn:
    def __init__(self, rows=None, missing=False) -> None:
        self.rows, self.missing, self.calls = rows or [], missing, []

    async def fetch(self, sql, *params):
        self.calls.append((sql, params))
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("relation does not exist")
        return self.rows


ROW = {
    "community_event_passage_id": "p1", "community_event_id": "e1", "video_id": "i7nJDo2fgzc",
    "watch_url": "https://www.youtube.com/watch?v=i7nJDo2fgzc&t=180s", "start_seconds": 180,
    "event_title": "Town hall", "event_date": dt.date(2026, 11, 1), "host_name": "Applied Digital",
    "project_name": "Polaris Forge 2", "city": "Harwood", "state_code": "ND", "state": "North Dakota",
    "snippet": "the <mark>water</mark> plan",
}


def test_passage_becomes_a_company_labelled_document_result() -> None:
    conn = _Conn([ROW])
    out = asyncio.run(search_postgres.search_data_center_meeting_passages_pg(conn, "water", "nd", "Harwood"))
    sql, params = conn.calls[0]
    assert "FROM data_center_community_event_passage" in sql and "ts_headline" in sql
    assert params[1:3] == ("ND", "Harwood")
    r = out[0]
    assert r.result_type == "document" and r.url.endswith("&t=180s")
    assert "not a government meeting" in r.subtitle and "Applied Digital" in r.subtitle
    assert r.description == "the <mark>water</mark> plan"
    assert r.metadata["community_event_id"] == "e1" and r.metadata["start_seconds"] == 180.0


def test_missing_table_gives_no_results() -> None:
    assert asyncio.run(search_postgres.search_data_center_meeting_passages_pg(_Conn(missing=True), "water")) == []


def test_model_never_reads_news_coverage_as_the_meeting() -> None:
    sql = (Path(__file__).resolve().parents[1] / "dbt_project/models/marts/data_center_community_event_passage.sql").read_text()
    assert "source_role = 'recording'" in sql
    assert "source_role = 'news_coverage'" in sql and "not exists" in sql
