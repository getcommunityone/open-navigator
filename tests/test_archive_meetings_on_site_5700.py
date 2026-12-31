"""#5700: an archive.org recording ('ia:<identifier>') is a meeting like any other: its page, its words, and no meeting twice.

Every title, place and person here is made up. The DB layer is a fake connection that answers by the table a query names.
"""

from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx
import pytest
from fastapi import FastAPI

from api import content_safety
from api.routes import internet_archive_meetings, meetings, search_postgres

IA = "ia:extv-City_Council_10-27-26"
YOUTUBE = "abcdefghijk"
PRIVATE = "Johnathan Pemberton of 4127 Elmwood Street asked for a variance."
ITEM = {"meeting_title": "City Council 10-27-26", "meeting_date": "2026-10-27", "jurisdiction_id": "example_01",
        "jurisdiction_name": "Example City", "city": "Example City", "state_code": "AL"}


class _Conn:
    """fetchval/fetchrow/fetch return the first answer whose key is in the SQL; everything asked is kept."""

    def __init__(self, **answers: Any):
        self.answers, self.asked = answers, []

    async def _answer(self, sql: str, *params: Any):
        self.asked.append((sql, params))
        return next((v for k, v in self.answers.items() if k in sql), None)

    fetchval = fetchrow = _answer

    async def fetch(self, sql: str, *params: Any):
        return await self._answer(sql, *params) or []


def _get(monkeypatch, conn: _Conn, path: str, **params: Any) -> httpx.Response:
    class _Acquire:
        async def __aenter__(self):
            return conn

        async def __aexit__(self, *_):
            return None

    async def pool():
        return type("Pool", (), {"acquire": lambda _self: _Acquire()})()

    async def no_officials(*_a, **_k):
        return None

    app = FastAPI()
    for module in (meetings, internet_archive_meetings):
        monkeypatch.setattr(module, "get_db_pool", pool)
        monkeypatch.setattr(module, "ensure_officials", no_officials)
        app.include_router(module.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
            return await client.get(path, params=params)

    return asyncio.run(go())


def _page(video_id: str) -> str:
    return next(r.path for r in meetings.router.routes if "by-video" in r.path).replace("{video_id}", quote(video_id, safe=""))


def test_a_recording_with_no_other_copy_opens_with_its_title_day_and_town(monkeypatch) -> None:
    place = [{"jurisdiction_id": "example_01", "name": "Example City", "display_name": "Example City", "state_code": "AL"}]
    conn = _Conn(**{"FROM meeting_internet_archive a\n    JOIN jurisdictions": ITEM, "FROM jurisdictions": place})
    body = _get(monkeypatch, conn, "/api" + _page(IA)).json()
    assert (body["video_id"], body["title"], body["meeting_date"]) == (IA, "City Council 10-27-26", "2026-10-27")
    assert body["jurisdiction_id"] == "example_01"


def test_a_copy_of_a_youtube_meeting_opens_that_meeting(monkeypatch) -> None:
    held = {**ITEM, "meeting_title": "Council"}
    conn = _Conn(**{"k.match_rule <> 'same_meeting_part'": YOUTUBE, "FROM recent_transcribed_meeting": held})
    body = _get(monkeypatch, conn, "/api" + _page(IA)).json()
    assert body["video_id"] == YOUTUBE


@pytest.mark.parametrize("bad", ["ia:", "ia:../etc", "ia:a b", "ia:-x"])
def test_an_id_archive_org_could_not_have_given_is_refused(monkeypatch, bad: str) -> None:
    conn = _Conn()
    assert _get(monkeypatch, conn, "/api" + _page(bad)).status_code >= 400
    assert conn.asked == []


def test_a_youtube_recording_never_asks_for_archive_org(monkeypatch) -> None:
    conn = _Conn()
    _get(monkeypatch, conn, "/api" + _page(YOUTUBE))
    assert not any("meeting_internet_archive" in sql for sql, _ in conn.asked)


def test_private_details_are_hidden_in_the_archive_transcript(monkeypatch) -> None:
    row = {"identifier": "x", "source": "s", "segment_count": 1, "duration_seconds": 9.0, "title": "City Council",
           "segments": [{"start": 1.0, "end": 2.0, "text": PRIVATE}], "jurisdiction_name": "Example City",
           "jurisdiction_type": "city", "state_code": "AL"}
    conn = _Conn(**{"bronze.internet_archive_transcript": row})
    text = _get(monkeypatch, conn, "/api/internet-archive-meetings/x/transcript").json()["segments"][0]["text"]
    assert "4127" not in text and "Pemberton" not in text


def test_the_towns_archive_list_leaves_out_meetings_its_own_list_has(monkeypatch) -> None:
    path = "/api/internet-archive-meetings"
    on, off = _Conn(), _Conn()
    _get(monkeypatch, on, path, jurisdiction_id="example_01", without_transcript="true")
    _get(monkeypatch, off, path, jurisdiction_id="example_01")
    assert all("'ia:' || m.identifier" in sql and "d.video_id = m.youtube_video_id" in sql for sql, _ in on.asked)
    assert not any("event_documents" in sql for sql, _ in off.asked)


def test_search_looks_up_the_main_copy_of_an_archive_recording() -> None:
    for sql in (search_postgres.meeting_key_sql("d.video_id"), search_postgres.not_copy_of_sql("d.video_id", "event_meeting"),
                search_postgres.not_copy_of_sql("d.video_id", "event_documents")):
        assert "openpublica:%" in sql and "ia:%" in sql


def test_the_unsafe_words_are_the_sites_own() -> None:
    macro = (Path(__file__).resolve().parents[1] / "dbt_project/macros/unsafe_listing_pattern.sql").read_text(encoding="utf-8")
    body = re.search(r"unsafe_listing_pattern\(\) -%\}\n(.*)\n\{%- endmacro", macro, re.DOTALL)
    assert body and body[1] == content_safety.UNSAFE_PG_PATTERN
