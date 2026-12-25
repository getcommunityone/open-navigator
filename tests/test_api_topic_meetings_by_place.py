"""GET /api/topics/{topic}/meetings-by-place (#1894): a topic's meetings in the governments of a clicked county.

The DB layer is mocked; rows are test stand-ins shaped like the marts, not warehouse figures.
"""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import topics

PATH = "/api/topics/{}/meetings-by-place"


class _Conn:
    def __init__(
        self,
        rows=None,
        error: Exception | None = None,
        pages=None,
        speakers=None,
        speaker_error: Exception | None = None,
        docs=None,
        doc_error: Exception | None = None,
    ):
        self.rows = rows or []
        self.error = error
        self.pages = pages or []
        self.speakers = speakers or []
        self.speaker_error = speaker_error
        self.docs = docs or []
        self.doc_error = doc_error
        self.calls: list[tuple[str, tuple[Any, ...]]] = []
        self.speaker_calls: list[tuple[str, tuple[Any, ...]]] = []
        self.doc_calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        if "FROM event_meeting " in sql:
            return self.pages
        if "FROM meeting_openpublica" in sql:
            return getattr(self, "recordings", [])
        if "FROM meeting_passage_speaker" in sql:
            self.speaker_calls.append((sql, params))
            if self.speaker_error:
                raise self.speaker_error
            return self.speakers
        if "FROM topic_document_link" in sql:
            self.doc_calls.append((sql, params))
            if self.doc_error:
                raise self.doc_error
            return self.docs
        self.calls.append((sql, params))
        if self.error:
            raise self.error
        return self.rows


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *_):
        return None


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


@pytest.fixture
def get(monkeypatch):
    def _get(conn: _Conn, topic: str, params: dict[str, Any]) -> httpx.Response:
        async def pool():
            return _Pool(conn)

        monkeypatch.setattr(topics, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(topics.router)

        async def go():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get(PATH.format(topic), params=params)

        return asyncio.run(go())

    return _get


def _row(vid: str, **kw: Any) -> dict[str, Any]:
    base = dict(
        passage_id=f"p_{vid}", video_id=vid, video_url=f"https://www.youtube.com/watch?v={vid}", meeting_title="Council meeting",
        meeting_date=date(2026, 5, 7), jurisdiction_id="town_1", jurisdiction_name="Townsville",
        start_seconds=120.9, evidence="a <mark>data</mark> <mark>center</mark> on Main Street", total_meetings=2,
    )
    base.update(kw)
    return base


def test_items_one_row_per_meeting_with_snippet_and_moment_link(get):
    conn = _Conn([_row("v1"), _row("v2", start_seconds=None, meeting_date=None, total_meetings=2)], pages=[{"video_id": "v1", "event_meeting_id": "em9"}])
    r = get(conn, "data-centers", {"state": "va", "jurisdiction_ids": "town_1,county_2"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["available"] is True and body["total"] == 2 and body["state_code"] == "VA"
    assert [i["meeting_id"] for i in body["items"]] == ["v1", "v2"]
    assert body["items"][0]["url"] == "/meetings/em9?t=120"
    assert body["items"][1]["url"] == "https://www.youtube.com/watch?v=v2"
    assert body["items"][0]["meeting_date"] == "2026-05-07" and body["items"][1]["meeting_date"] is None
    assert "<mark>data</mark>" in body["items"][0]["snippet"]
    sql, params = conn.calls[0]
    assert "DISTINCT ON (m.video_id)" in sql and "data_center_meeting_mention" in sql
    assert params == ("VA", ["town_1", "county_2"], 20)


def test_ids_are_capped_deduped_and_limit_validated(get):
    ids = ",".join(f"j{i}" for i in range(80)) + ",j0, ,"
    conn = _Conn([])
    r = get(conn, "data-centers", {"state": "VA", "jurisdiction_ids": ids, "limit": 5})
    assert r.status_code == 200
    assert len(conn.calls[0][1][1]) == topics.MAX_PLACE_IDS and conn.calls[0][1][2] == 5
    assert r.json()["total"] == 0 and r.json()["items"] == [] and r.json()["available"] is True
    assert get(_Conn(), "data-centers", {"state": "VA", "jurisdiction_ids": "a", "limit": 51}).status_code == 422


def test_no_ids_is_empty_without_a_query(get):
    conn = _Conn()
    r = get(conn, "data-centers", {"state": "VA", "jurisdiction_ids": " , "})
    assert r.status_code == 200 and r.json()["items"] == [] and conn.calls == []


def test_curated_topic_reads_topic_transcript_link(get):
    conn = _Conn([_row("v1", start_seconds=None, total_meetings=1)])
    r = get(conn, "100018", {"state": "VA", "jurisdiction_ids": "town_1"})
    assert r.status_code == 200
    sql, params = conn.calls[0]
    assert "topic_transcript_link" in sql and params == (100018, "VA", ["town_1"], 20)
    assert "JOIN meeting_video_jurisdiction v ON v.video_id = l.video_id" in sql


def test_curated_topic_falls_back_to_name_match_when_the_join_table_is_unpublished(get):
    class _Once(_Conn):
        async def fetch(self, sql, *params):
            if "meeting_video_jurisdiction" in sql:
                self.calls.append((sql, params))
                raise asyncpg.exceptions.UndefinedTableError("no meeting_video_jurisdiction")
            return await super().fetch(sql, *params)

    conn = _Once([_row("v1", total_meetings=1)])
    r = get(conn, "100018", {"state": "VA", "jurisdiction_ids": "town_1"})
    assert r.status_code == 200 and r.json()["available"] is True and r.json()["total"] == 1
    assert len(conn.calls) == 2 and "meeting_video_jurisdiction" not in conn.calls[1][0]


def test_unknown_topic_is_404(get):
    assert get(_Conn(), "nope", {"state": "VA", "jurisdiction_ids": "a"}).status_code == 404


def test_missing_table_is_unavailable_not_empty(get):
    r = get(_Conn(error=asyncpg.exceptions.UndefinedTableError("no table")), "data-centers", {"state": "VA", "jurisdiction_ids": "a"})
    assert r.status_code == 200 and r.json()["available"] is False and r.json()["items"] == []


def test_other_db_failure_is_503(get):
    r = get(_Conn(error=RuntimeError("boom")), "data-centers", {"state": "VA", "jurisdiction_ids": "a"})
    assert r.status_code == 503


def test_private_names_in_the_snippet_are_shortened(get, monkeypatch):
    async def fake(payload, fields, **kw):
        assert "snippet" in fields and "meeting_title" in fields and kw["state_code"] == "VA"
        for i in payload.items:
            i.snippet = i.snippet.replace("Jane Doe", "Jane D.")
        return payload

    monkeypatch.setattr(topics, "redact_response", fake)
    r = get(_Conn([_row("v1", evidence="said Jane Doe about the <mark>data center</mark>", total_meetings=1)]), "data-centers",
            {"state": "VA", "jurisdiction_ids": "town_1"})
    assert "Jane D." in r.json()["items"][0]["snippet"] and "Jane Doe" not in r.json()["items"][0]["snippet"]


def test_items_carry_youtube_id_and_start_seconds(get):
    conn = _Conn([
        _row("abcdefghijk"),
        _row("v2", video_url="https://example.gov/video/42", start_seconds=None),
    ])
    body = get(conn, "data-centers", {"state": "VA", "jurisdiction_ids": "town_1"}).json()
    first, second = body["items"]
    assert first["youtube_id"] == "abcdefghijk" and first["start_seconds"] == 120
    assert second["youtube_id"] is None and second["start_seconds"] is None


@pytest.mark.parametrize(
    ("url", "video_id", "expected"),
    [
        ("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=30s", "row_id", "dQw4w9WgXcQ"),
        ("https://youtu.be/dQw4w9WgXcQ?t=5", None, "dQw4w9WgXcQ"),
        ("https://m.youtube.com/live/dQw4w9WgXcQ", None, "dQw4w9WgXcQ"),
        ("https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?start=9", None, "dQw4w9WgXcQ"),
        ("https://www.youtube.com/shorts/dQw4w9WgXcQ", None, "dQw4w9WgXcQ"),
        # A YouTube URL whose path names no id: the row's own 11-character id.
        ("https://www.youtube.com/channel/UCxyz", "dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://www.youtube.com/watch?v=short", "nope", None),
        # Not YouTube: never an id, even when the row's id looks like one.
        ("https://granicus.example.gov/player/clip/123", "dQw4w9WgXcQ", None),
        ("https://notyoutube.com/watch?v=dQw4w9WgXcQ", None, None),
        (None, "dQw4w9WgXcQ", None),
    ],
)
def test_youtube_id_from_url(url, video_id, expected):
    assert topics.youtube_id_from_url(url, video_id) == expected


def test_shape_place_meeting_keeps_existing_fields():
    m = topics.shape_place_meeting(_row("dQw4w9WgXcQ", start_seconds=7.6), {})
    assert m.meeting_id == "dQw4w9WgXcQ" and m.jurisdiction_name == "Townsville" and m.meeting_title == "Council meeting"
    assert m.url == "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=7s"
    assert m.youtube_id == "dQw4w9WgXcQ" and m.start_seconds == 7


def test_items_name_the_speaker_only_where_the_record_does(get):
    speakers = [
        {"passage_id": "p_v1", "speaker_kind": "resident", "speaker_display_name": "Jane Doe", "speaker_role": "Resident"},
        {"passage_id": "p_v2", "speaker_kind": "official", "speaker_display_name": "Pat Mayor Smith", "speaker_role": "Mayor"},
    ]
    conn = _Conn([_row("v1"), _row("v2"), _row("v3")], speakers=speakers)
    items = get(conn, "data-centers", {"state": "VA", "jurisdiction_ids": "town_1"}).json()["items"]
    assert (items[0]["speaker_label"], items[0]["speaker_role"]) == ("Jane D.", "Resident")
    assert (items[1]["speaker_label"], items[1]["speaker_role"]) == ("Pat Mayor Smith", "Mayor")
    assert items[2]["speaker_label"] is None and items[2]["speaker_role"] is None
    sql, params = conn.speaker_calls[0]
    assert "s.data_center_meeting_mention_id = ANY" in sql and "attribution_tier" in sql
    assert params == (["p_v1", "p_v2", "p_v3"],)


def test_curated_topic_speakers_are_keyed_by_the_link(get):
    conn = _Conn([_row("v1", total_meetings=1)], speakers=[
        {"passage_id": "p_v1", "speaker_kind": "resident", "speaker_display_name": "Sam", "speaker_role": None},
    ])
    items = get(conn, "100018", {"state": "VA", "jurisdiction_ids": "town_1"}).json()["items"]
    assert items[0]["speaker_label"] == "Sam" and items[0]["speaker_role"] is None
    assert "s.topic_transcript_link_id = ANY" in conn.speaker_calls[0][0]
    assert "l.topic_transcript_link_id AS passage_id" in conn.calls[0][0]


def test_missing_speaker_table_still_serves_the_meetings(get):
    conn = _Conn([_row("v1", total_meetings=1)], speaker_error=asyncpg.exceptions.UndefinedTableError("no speakers"))
    r = get(conn, "data-centers", {"state": "VA", "jurisdiction_ids": "town_1"})
    assert r.status_code == 200 and r.json()["items"][0]["speaker_label"] is None


def test_open_publica_meeting_plays_its_youtube_recording_at_the_quote_and_keeps_the_citation_link(get):
    """#2725: an 'openpublica:<id>' passage has no YouTube id of its own; the card plays the meeting's YouTube recording
    from start_seconds, and the openpublica.com page stays the citation (url / meeting_url are untouched)."""
    row = _row("openpublica:m1", video_url="https://www.openpublica.com/meetings/m1", start_seconds=61.0)
    conn = _Conn([row, _row("openpublica:m2", video_url="https://www.openpublica.com/meetings/m2")])
    conn.recordings = [{"video_id": "openpublica:m1", "youtube_id": "dQw4w9WgXcQ"}]
    r = get(conn, "100018", {"state": "VA", "jurisdiction_ids": "town_1"})
    assert r.status_code == 200, r.text
    first, second = r.json()["items"]
    assert first["youtube_id"] == "dQw4w9WgXcQ" and first["start_seconds"] == 61
    assert first["url"] == "https://www.openpublica.com/meetings/m1"
    assert second["youtube_id"] is None  # a recording on Granicus / archive.org is not played from YouTube


def _doc_row(doc_id: str, **kw: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "event_meeting_document_id": doc_id,
        "jurisdiction_id": "tuscaloosa_01125",
        "jurisdiction_name": "Tuscaloosa County",
        "meeting_date": date(2026, 6, 3),
        "document_type": "minutes",
        "document_url": "https://public.powerdms.com/TuscaloosaAL/documents/2831328",
        "meeting_title": "County Commission",
        "evidence": "approved $8,400 for the <mark>Animal Shelter</mark> Maintenance Fund",
        "total_documents": 1,
    }
    base.update(kw)
    return base


def test_documents_are_excluded_by_default(get):
    conn = _Conn([_row("v1", total_meetings=1)], docs=[_doc_row("d1")])
    r = get(conn, "100017", {"state": "AL", "jurisdiction_ids": "tuscaloosa_01125"})
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1 and body["document_total"] == 0
    assert [i["kind"] for i in body["items"]] == ["meeting"]
    assert conn.doc_calls == []


def test_include_documents_returns_minutes_and_orders_newest_first(get):
    meeting = _row("v1", meeting_date=date(2026, 8, 1), total_meetings=1)
    d_new = _doc_row("d_new", meeting_date=date(2026, 11, 4), total_documents=2)
    d_old = _doc_row("d_old", meeting_date=date(2026, 6, 3), total_documents=2)
    conn = _Conn([meeting], docs=[d_new, d_old])
    r = get(conn, "100017", {"state": "AL", "jurisdiction_ids": "tuscaloosa_01125", "include_documents": "true", "limit": 2})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["available"] is True and body["total"] == 3 and body["document_total"] == 2
    assert [i["meeting_id"] for i in body["items"]] == ["doc:d_new", "v1"]
    first = body["items"][0]
    assert first["kind"] == "document" and first["document_type"] == "minutes"
    assert first["url"] == "https://public.powerdms.com/TuscaloosaAL/documents/2831328"
    assert first["start_seconds"] is None and first["youtube_id"] is None


def test_include_documents_redacts_resident_names_and_addresses(get):
    doc = _doc_row(
        "d_priv",
        meeting_date=date(2026, 11, 4),
        evidence="Ms. Jane Doe, who stated she lives at 123 Oak Street, spoke about noise at the <mark>animal shelter</mark>.",
    )
    conn = _Conn([], docs=[doc])
    r = get(conn, "100017", {"state": "AL", "jurisdiction_ids": "tuscaloosa_01125", "include_documents": "true"})
    assert r.status_code == 200, r.text
    snippet = r.json()["items"][0]["snippet"]
    assert "Jane Doe" not in snippet
    assert "123 Oak Street" not in snippet
    assert "<mark>animal shelter</mark>" in snippet


def test_include_documents_survives_missing_table(get):
    conn = _Conn([_row("v1", total_meetings=1)], doc_error=asyncpg.exceptions.UndefinedTableError("no topic_document_link"))
    r = get(conn, "100017", {"state": "AL", "jurisdiction_ids": "tuscaloosa_01125", "include_documents": "true"})
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True and body["total"] == 1
    assert [i["meeting_id"] for i in body["items"]] == ["v1"]


def test_include_documents_same_date_order_and_undated_last(get):
    meeting = _row("v_same", meeting_date=date(2026, 6, 3), total_meetings=1)
    d_agenda = _doc_row("d_ag", meeting_date=date(2026, 6, 3), document_type="agenda", total_documents=3)
    d_minutes = _doc_row("d_mn", meeting_date=date(2026, 6, 3), document_type="minutes", total_documents=3)
    d_undated = _doc_row("d_none", meeting_date=None, document_type="minutes", total_documents=3)
    conn = _Conn([meeting], docs=[d_agenda, d_minutes, d_undated])
    r = get(conn, "100017", {"state": "AL", "jurisdiction_ids": "tuscaloosa_01125", "include_documents": "true", "limit": 10})
    assert r.status_code == 200, r.text
    assert [i["meeting_id"] for i in r.json()["items"]] == ["v_same", "doc:d_mn", "doc:d_ag", "doc:d_none"]


def test_include_documents_school_district_redacts_given_names(get):
    doc = _doc_row(
        "d_school",
        jurisdiction_id="unified_0100001",
        jurisdiction_name="Unified District 1",
        jurisdiction_type="school_district",
        meeting_title="Regular Board Meeting",
        meeting_date=date(2026, 5, 1),
        evidence="Student Jordan Miller testified about the <mark>animal shelter</mark>.",
    )
    conn = _Conn([], docs=[doc])
    r = get(conn, "100017", {"state": "AL", "jurisdiction_ids": "unified_0100001", "include_documents": "true"})
    assert r.status_code == 200, r.text
    item = r.json()["items"][0]
    assert item["jurisdiction_type"] == "school_district"
    assert "Jordan Miller" not in item["snippet"]
    assert "Jordan M." not in item["snippet"]
    assert "[name]" in item["snippet"]


def test_include_documents_ignored_for_data_centers(get):
    conn = _Conn([_row("v1", total_meetings=1)], docs=[_doc_row("d1")])
    r = get(conn, "data-centers", {"state": "AL", "jurisdiction_ids": "tuscaloosa_01125", "include_documents": "true"})
    assert r.status_code == 200
    assert conn.doc_calls == []
    assert [i["meeting_id"] for i in r.json()["items"]] == ["v1"]


# --- #5306: unsafe or explicit text is left out of topic quotes --------------------------------------------------


def test_curated_topic_leaves_out_unsafe_snippet_and_title(get):
    """#5306: unsafe text in transcript snippet or meeting title is excluded while safe quotes remain."""
    safe = _row("v_safe", meeting_title="City Council Budget Hearing", evidence="discussed <mark>housing</mark> funding", total_meetings=3)
    unsafe_snip = _row("v_snip", meeting_title="City Council", evidence="link to free crypto giveaway and xxx videos", total_meetings=3)
    unsafe_title = _row("v_title", meeting_title="Adult entertainment zoning permit", evidence="regular meeting text", total_meetings=3)
    conn = _Conn([safe, unsafe_snip, unsafe_title])
    r = get(conn, "100018", {"state": "VA", "jurisdiction_ids": "town_1"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert [i["meeting_id"] for i in body["items"]] == ["v_safe"]
    assert body["total"] == 1
    assert "sexually explicit" in conn.calls[0][0]


def test_curated_topic_leaves_out_unsafe_document_quote(get):
    """#5306: unsafe text in minutes/agenda evidence is excluded and document_total adjusted."""
    safe_doc = _doc_row("d_safe", evidence="approved grant for <mark>shelter</mark>", total_documents=2)
    unsafe_doc = _doc_row("d_unsafe", evidence="spam ad: online casino bonus and nsfw links", total_documents=2)
    conn = _Conn([], docs=[safe_doc, unsafe_doc])
    r = get(conn, "100017", {"state": "AL", "jurisdiction_ids": "tuscaloosa_01125", "include_documents": "true"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert [i["meeting_id"] for i in body["items"]] == ["doc:d_safe"]
    assert body["document_total"] == 1
    assert body["total"] == 1
    assert "sexually explicit" in conn.doc_calls[0][0]


def test_data_centers_leaves_out_unsafe_quote_and_filters_in_sql(get):
    safe = _row("v_ok", evidence="proposed <mark>data center</mark> substation", total_meetings=2)
    unsafe = _row("v_bad", evidence="sexually explicit spam message", total_meetings=2)
    conn = _Conn([safe, unsafe])
    r = get(conn, "data-centers", {"state": "VA", "jurisdiction_ids": "town_1"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert [i["meeting_id"] for i in body["items"]] == ["v_ok"]
    assert body["total"] == 1
    assert "sexually explicit" in conn.calls[0][0]


def test_curated_topic_name_fallback_sql_filters_unsafe_text(get):
    class _Once(_Conn):
        async def fetch(self, sql, *params):
            if "meeting_video_jurisdiction" in sql:
                self.calls.append((sql, params))
                raise asyncpg.exceptions.UndefinedTableError("no meeting_video_jurisdiction")
            return await super().fetch(sql, *params)

    conn = _Once([_row("v_ok", total_meetings=1)])
    r = get(conn, "100018", {"state": "VA", "jurisdiction_ids": "town_1"})
    assert r.status_code == 200
    assert len(conn.calls) == 2
    assert "sexually explicit" in conn.calls[1][0]
