"""Internet Archive catalog (#4740): parsing, paging, retries and resume, with no network and no database."""

from __future__ import annotations

import json
from datetime import date

import httpx
import pytest
from ingestion.internet_archive import catalog as c

# --- YouTube id at the end of an identifier ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("identifier", "expected"),
    [
        ("shrevpla-December_17_2026_Meeting-vMgsytvK4aU", "vMgsytvK4aU"),
        ("shtvmi-12-15-26_City_Council_Meeting-7U_x5-xxvWc", "7U_x5-xxvWc"),
        ("altvmn-Albert_Lea_City_Council_Meeting_DATE-quinVUS_Z4g", "quinVUS_Z4g"),
        ("me-August_11_2025_Select_Board_Meeting-_2wmycteMXg", "_2wmycteMXg"),
        ("openpublica-omaha-nebraska-6mwl-LgKp14", "6mwl-LgKp14"),
        ("wlooia-Veterans_Day_2026--Hbiulw6sD8", "-Hbiulw6sD8"),
        ("ormance_2026_Orlando_State_of_Downtown-HaCya-90-Jc", "HaCya-90-Jc"),
        ("d-Join_all_of_Frederick_In_the_Streets-WY-RmjAms_s", "WY-RmjAms_s"),
        ("x-Historic_Preservation-ijpyhvrmfsc", "ijpyhvrmfsc"),
        ("x-Historic_Preservation-FSRSPXLZZII", "FSRSPXLZZII"),
    ],
)
def test_youtube_id_kept(identifier, expected):
    assert c.youtube_id_from_identifier(identifier) == expected


@pytest.mark.parametrize(
    "identifier",
    [
        "01.13.2026_Marshall_City_Council_Meeting",
        "01.05.2026_Marshall_Public_Schools_Board_Meeting",
        "council-Legislature",
        "x-Albertville",
        "03.21.2025_Tiger_Talk_-_March_2025",
        "ma-Warner_s_Pond_Management_Committee_-_May_7_2026",
        "06.17.2026_Senior_Compass_-_Peter_Thor",
        "1-6-26-council-swearing-in-ceremony",
        "11-17-25-csr-trust-board",
        "11801-1-planning-board-102325-live",
        "OrleansMA-Ch18CPC-02-06-2025a",
        "50501-lakeland-3-4-2025-540p",
        "HFAM_TOV_LWTL-WaterRights",
        "Commission_-_February_9_2026_-_2026-02-09_18_30_00",
        "ublica-new_york_city-new_york-legistar-nyc-1460060",
        "nacodtx-City_Council_Meeting_-_2025_03_17",
    ],
)
def test_words_and_dates_are_not_ids(identifier):
    assert c.youtube_id_from_identifier(identifier) is None


def test_youtube_id_empty():
    assert c.youtube_id_from_identifier(None) is None
    assert c.youtube_id_from_identifier("") is None


# --- query and item parsing -------------------------------------------------------------------------------------------


def test_build_query():
    q = c.build_query("community_media", date(2025, 1, 1))
    assert (
        q
        == "collection:community_media AND mediatype:movies AND date:[2025-01-01 TO 9999-12-31]"
    )
    assert c.build_query("x", None, None) == "collection:x"


def test_parse_item():
    row = c.parse_item(
        {
            "identifier": "a-vMgsytvK4aU",
            "title": " City Council ",
            "date": "2026-12-17T00:00:00Z",
            "creator": "City of Shreveport",
            "subject": ["Louisiana", "Shreveport"],
            "collection": "community_media",
            "item_size": "123",
            "files_count": 4,
            "format": ["MP3", "SubRip"],
        }
    )
    assert (
        row
        and row.meeting_date == date(2026, 12, 17)
        and row.subjects == ["Louisiana", "Shreveport"]
    )
    assert (
        row.collections == ["community_media"]
        and row.item_bytes == 123
        and row.youtube_video_id == "vMgsytvK4aU"
    )
    assert (
        row.title == "City Council"
        and row.creator == "City of Shreveport"
        and row.formats == ["MP3", "SubRip"]
    )
    assert row.mp3_file is None and row.mp3_bytes is None
    assert c.parse_item({"title": "no id"}) is None


def test_parse_item_lists_and_bad_values():
    row = c.parse_item(
        {
            "identifier": "x",
            "creator": ["A", "B"],
            "title": ["T1", "T2"],
            "date": "sometime",
            "subject": "One",
        }
    )
    assert (
        row
        and row.creator == "A; B"
        and row.title == "T1 T2"
        and row.meeting_date is None
    )
    assert row.subjects == ["One"] and row.collections == [] and row.item_bytes is None


# --- DDL and upsert SQL -----------------------------------------------------------------------------------------------


def test_ddl_matches_contract():
    ddl = " ".join(c.DDL.split())
    assert f"CREATE TABLE IF NOT EXISTS {c.TABLE}" in ddl
    for col in (
        "identifier text PRIMARY KEY",
        "title text",
        "meeting_date date",
        "creator text",
        "subjects text[]",
        "youtube_video_id text",
        "mp3_file text",
        "mp3_bytes bigint",
        "collections text[]",
        "fetched_at timestamptz",
    ):
        assert col in ddl, col
    assert f"ALTER TABLE {c.TABLE} ADD COLUMN IF NOT EXISTS description text;" in ddl
    assert c.TABLE == "bronze.bronze_internet_archive_item"


def test_upsert_sql_shape():
    sql = c.UPSERT_SQL
    assert sql.startswith(f"INSERT INTO {c.TABLE} ({', '.join(c.COLUMNS)}) VALUES %s")
    assert "ON CONFLICT (identifier) DO UPDATE SET" in sql
    assert "identifier = EXCLUDED.identifier" not in sql
    assert all(
        f"{col} = EXCLUDED.{col}" in sql
        for col in c.COLUMNS
        if col not in {"identifier", "description"}
    )
    # a later read with no description keeps the one we hold (#5717)
    assert "description = COALESCE(EXCLUDED.description, bronze_internet_archive_item.description)" in sql


class _FakeCursor:
    def __init__(self, log):
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, args=None):
        self.log.append(("execute", sql))


class _FakeConn:
    def __init__(self):
        self.log: list = []
        self.commits = 0

    def cursor(self):
        return _FakeCursor(self.log)

    def commit(self):
        self.commits += 1


def test_upsert_passes_rows_in_column_order(monkeypatch):
    calls = []

    def fake_execute_values(cur, sql, values, page_size):
        calls.append((sql, values, page_size))

    import psycopg2.extras

    monkeypatch.setattr(psycopg2.extras, "execute_values", fake_execute_values)
    conn = _FakeConn()
    row = c.parse_item(
        {
            "identifier": "a-vMgsytvK4aU",
            "subject": ["S"],
            "collection": ["community_media"],
        }
    )
    assert c.upsert(conn, [row]) == 1
    sql, values, _ = calls[0]
    assert sql == c.UPSERT_SQL and conn.commits == 1
    assert values[0][:6] == ("a-vMgsytvK4aU", None, None, None, ["S"], "vMgsytvK4aU")
    assert len(values[0]) == len(c.COLUMNS)


def test_to_date_converts_late_evening_utc_timestamp_to_local_date():
    from datetime import date

    assert c._to_date("2026-12-17T01:30:00Z") == date(2026, 12, 16)
    assert c._to_date("2026-12-17T00:00:00Z") == date(2026, 12, 17)  # midnight UTC = date-only sentinel
    assert c._to_date("2026-12-16T19:00:00Z") == date(2026, 12, 16)
    assert c._to_date("2026-12-16T23:30:00-05:00") == date(2026, 12, 16)
    assert c._to_date("2026-12-16") == date(2026, 12, 16)
    assert c._to_date(None) is None
    assert c._to_date("not-a-date") is None


# --- paging, stops and retries ----------------------------------------------------------------------------------------


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_iter_pages_follows_cursor_and_pauses():
    seen, sleeps = [], []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req.url.params.get("cursor"))
        if req.url.params.get("cursor") is None:
            return httpx.Response(
                200, json={"items": [{"identifier": "a"}], "cursor": "c1", "total": 2}
            )
        return httpx.Response(200, json={"items": [{"identifier": "b"}], "total": 2})

    pages = list(c.iter_pages(_client(handler), "q", 100, 2.0, sleep=sleeps.append))
    assert [p.items[0]["identifier"] for p in pages] == ["a", "b"]
    assert [(p.cursor, p.next_cursor) for p in pages] == [(None, "c1"), ("c1", None)]
    assert seen == [None, "c1"] and sleeps == [2.0]


def test_requests_identify_as_open_navigator():
    agents = []

    def handler(req):
        agents.append(req.headers.get("user-agent"))
        return httpx.Response(200, json={"items": []})

    client = httpx.Client(
        transport=httpx.MockTransport(handler), headers={"User-Agent": c.USER_AGENT}
    )
    list(c.iter_pages(client, "q", sleep=lambda s: None))
    assert agents and agents[0].startswith("open-navigator/")


@pytest.mark.parametrize("status", [403, 429])
def test_block_stops_at_once_without_retry(status):
    calls, sleeps = [], []

    def handler(req):
        calls.append(1)
        return httpx.Response(status)

    with pytest.raises(c.ArchiveBlocked) as info:
        list(c.iter_pages(_client(handler), "q", cursor="cur9", sleep=sleeps.append))
    assert len(calls) == 1 and sleeps == [] and info.value.cursor == "cur9"


def _flaky(failures):
    """A handler that fails with each item of ``failures`` in turn, then answers one last page."""
    state = {"n": 0}

    def handler(req):
        i = state["n"]
        state["n"] += 1
        if i < len(failures):
            f = failures[i]
            if isinstance(f, int):
                return httpx.Response(f)
            if f == "truncated":
                return httpx.Response(200, content=b'{"items": [{"identifier": "a"')
            raise f
        return httpx.Response(200, json={"items": [{"identifier": "ok"}], "total": 1})

    return handler, state


def test_transient_errors_retry_then_succeed():
    handler, state = _flaky(
        [
            httpx.RemoteProtocolError(
                "Server disconnected without sending a response."
            ),
            httpx.ReadError("incomplete read"),
            503,
            "truncated",
        ]
    )
    sleeps = []
    pages = list(c.iter_pages(_client(handler), "q", sleep=sleeps.append))
    assert pages[0].items == [{"identifier": "ok"}]
    assert state["n"] == 5 and sleeps == [30.0, 60.0, 120.0, 240.0]


def test_retry_exhaustion_stops_with_cursor():
    handler, state = _flaky([httpx.ConnectError("refused")] * 10)
    sleeps = []
    with pytest.raises(c.ArchiveUnavailable) as info:
        list(
            c.iter_pages(
                _client(handler),
                "q",
                cursor="curX",
                sleep=sleeps.append,
                retry_delays=(1.0, 2.0),
            )
        )
    assert state["n"] == 3 and sleeps == [1.0, 2.0] and info.value.cursor == "curX"


def test_client_error_is_not_retried():
    handler, state = _flaky([400])
    with pytest.raises(httpx.HTTPStatusError):
        list(c.iter_pages(_client(handler), "q", sleep=lambda s: None))
    assert state["n"] == 1


# --- run(): limit, resume file ----------------------------------------------------------------------------------------


def _pages_handler(pages):
    """Serve ``pages`` (lists of identifiers) chained by cursors p1, p2, ...; record the cursors asked for."""
    asked = []

    def handler(req):
        cur = req.url.params.get("cursor")
        asked.append(cur)
        i = 0 if cur is None else int(cur[1:])
        body = {
            "items": [{"identifier": x} for x in pages[i]],
            "total": sum(map(len, pages)),
        }
        if i + 1 < len(pages):
            body["cursor"] = f"p{i + 1}"
        return httpx.Response(200, json=body)

    return handler, asked


def _args(tmp_path, *extra):
    args = c.build_parser().parse_args(
        [
            "--min-interval",
            "1",
            "--resume-file",
            str(tmp_path / "resume.json"),
            "--dsn",
            "postgresql://x/y",
            *extra,
        ]
    )
    args.retry_delays = (0.0,)
    return args


@pytest.fixture
def no_sleep(monkeypatch):
    monkeypatch.setattr(c.time, "sleep", lambda s: None)


@pytest.fixture
def fake_upsert(monkeypatch):
    written = []
    monkeypatch.setattr(
        c,
        "upsert",
        lambda conn, rows: written.extend(r.identifier for r in rows) or len(rows),
    )
    return written


def test_run_apply_writes_resume_after_each_page(
    tmp_path, monkeypatch, no_sleep, fake_upsert
):
    handler, asked = _pages_handler([["a", "b"], ["c"], ["d"]])
    saved = []
    real_save = c.save_resume

    def spy(path, query, cursor, n):
        real_save(path, query, cursor, n)
        saved.append(json.loads(path.read_text())["cursor"])

    monkeypatch.setattr(c, "save_resume", spy)
    rc = c.run(
        _args(tmp_path, "--limit", "0", "--apply"),
        client=_client(handler),
        conn=_FakeConn(),
    )
    assert (
        rc == 0 and fake_upsert == ["a", "b", "c", "d"] and asked == [None, "p1", "p2"]
    )
    assert saved == ["p1", "p2", None]
    state = json.loads((tmp_path / "resume.json").read_text())
    assert state["completed_at"] and state["items_written"] == 4


def test_run_resumes_from_saved_cursor(tmp_path, no_sleep, fake_upsert):
    args = _args(tmp_path, "--limit", "0", "--apply")
    query = c.build_query(
        args.collection,
        date.fromisoformat(args.since) if args.since else None,
        args.mediatype,
    )
    c.save_resume(tmp_path / "resume.json", query, "p1", 2)
    handler, asked = _pages_handler([["a", "b"], ["c"], ["d"]])
    assert c.run(args, client=_client(handler), conn=_FakeConn()) == 0
    assert asked == ["p1", "p2"] and fake_upsert == ["c", "d"]
    assert json.loads((tmp_path / "resume.json").read_text())["items_written"] == 4


def test_run_cursor_flag_and_fresh_override_resume_file(
    tmp_path, no_sleep, fake_upsert
):
    args = _args(tmp_path, "--limit", "0", "--apply")
    query = c.build_query(args.collection, None, args.mediatype)
    c.save_resume(tmp_path / "resume.json", query, "p1", 2)
    handler, asked = _pages_handler([["a"], ["b"], ["c"]])
    assert (
        c.run(
            _args(tmp_path, "--limit", "0", "--apply", "--cursor", "p2"),
            client=_client(handler),
            conn=_FakeConn(),
        )
        == 0
    )
    assert asked == ["p2"]
    c.save_resume(tmp_path / "resume.json", query, "p1", 2)
    handler, asked = _pages_handler([["a"], ["b"], ["c"]])
    assert (
        c.run(
            _args(tmp_path, "--limit", "0", "--apply", "--fresh"),
            client=_client(handler),
            conn=_FakeConn(),
        )
        == 0
    )
    assert asked == [None, "p1", "p2"]


def test_resume_file_for_other_query_or_finished_is_ignored(tmp_path):
    path = tmp_path / "r.json"
    c.save_resume(path, "q-other", "p1", 1)
    assert c.load_resume(path, "q") is None
    c.save_resume(path, "q", None, 5)
    assert c.load_resume(path, "q") is None
    c.save_resume(path, "q", "p3", 5)
    assert c.load_resume(path, "q")["cursor"] == "p3"
    path.write_text("{not json")
    assert c.load_resume(path, "q") is None


def test_run_limit_cuts_page_and_resumes_from_its_start(
    tmp_path, no_sleep, fake_upsert
):
    handler, asked = _pages_handler([["a", "b"], ["c", "d", "e"], ["f"]])
    rc = c.run(
        _args(tmp_path, "--limit", "3", "--apply"),
        client=_client(handler),
        conn=_FakeConn(),
    )
    assert rc == 0 and fake_upsert == ["a", "b", "c"] and asked == [None, "p1"]
    # the cut page is read again on resume (upserts are idempotent), so "d" and "e" are not skipped
    assert json.loads((tmp_path / "resume.json").read_text())["cursor"] == "p1"


def test_run_dry_run_writes_nothing(tmp_path, no_sleep, fake_upsert):
    handler, asked = _pages_handler([["a", "b"], ["c"]])
    assert c.run(_args(tmp_path, "--limit", "0"), client=_client(handler)) == 0
    assert (
        fake_upsert == []
        and not (tmp_path / "resume.json").exists()
        and asked == [None, "p1"]
    )


def test_run_block_returns_3_and_keeps_cursor(tmp_path, no_sleep, fake_upsert):
    def handler(req):
        if req.url.params.get("cursor") is None:
            return httpx.Response(
                200, json={"items": [{"identifier": "a"}], "cursor": "p1"}
            )
        return httpx.Response(429)

    assert (
        c.run(
            _args(tmp_path, "--limit", "0", "--apply"),
            client=_client(handler),
            conn=_FakeConn(),
        )
        == 3
    )
    assert (
        fake_upsert == ["a"]
        and json.loads((tmp_path / "resume.json").read_text())["cursor"] == "p1"
    )


def test_run_retry_exhaustion_returns_4(tmp_path, no_sleep, fake_upsert):
    def handler(req):
        raise httpx.RemoteProtocolError("dropped")

    assert (
        c.run(
            _args(tmp_path, "--limit", "0", "--apply"),
            client=_client(handler),
            conn=_FakeConn(),
        )
        == 4
    )


def test_main_rejects_bad_flags(monkeypatch):
    monkeypatch.delenv("OPEN_NAVIGATOR_DATABASE_URL", raising=False)
    monkeypatch.delenv("LOCAL_DATABASE_URL", raising=False)
    assert c.main(["--min-interval", "0.1"]) == 2
    assert c.main(["--count", "50"]) == 2
    assert c.main(["--limit", "-1"]) == 2
    assert c.main(["--apply"]) == 2


# --- descriptions (#5717) ---------------------------------------------------------------------------------------------


def test_the_catalog_asks_for_and_keeps_the_description():
    assert "description" in c.FIELDS.split(",")
    assert c.parse_item({"identifier": "a", "description": " Agenda: x "}).description == "Agenda: x"
    assert c.parse_item({"identifier": "a", "description": ["One", "Two\x00"]}).description == "One\nTwo"
    for raw in ({}, {"description": ""}, {"description": []}, {"description": "  "}):
        assert c.parse_item({"identifier": "a", **raw}).description is None


def _search_handler(pages):
    """Serve pages of (identifier, description) pairs; record what was asked."""
    asked = []

    def handler(req):
        asked.append(dict(req.url.params))
        cur = req.url.params.get("cursor")
        i = 0 if cur is None else int(cur[1:])
        body = {"items": [{"identifier": x, "description": d} for x, d in pages[i]]}
        if i + 1 < len(pages):
            body["cursor"] = f"p{i + 1}"
        return httpx.Response(200, json=body)

    return handler, asked


@pytest.fixture
def fake_fill(monkeypatch):
    filled = []
    monkeypatch.setattr(
        c,
        "fill_descriptions",
        lambda conn, rows: filled.extend(r.identifier for r in rows) or len(rows),
    )
    return filled


def test_fill_searches_descriptions_and_never_adds_rows(tmp_path, no_sleep, fake_upsert, fake_fill):
    handler, asked = _search_handler([[("a", "Agenda: x")], [("b", "Minutes: y")]])
    args = _args(tmp_path, "--limit", "0", "--since", "2025-01-01", "--fill-descriptions", "--apply")
    conn = _FakeConn()
    assert c.run(args, client=_client(handler), conn=conn) == 0
    assert fake_fill == ["a", "b"] and fake_upsert == []
    assert asked[0]["q"] == (
        "collection:community_media AND mediatype:movies AND date:[2025-01-01 TO 9999-12-31]"
        " AND description:(agenda OR minutes)"
    )
    assert asked[0]["fields"] == "identifier,description"
    assert any("ADD COLUMN IF NOT EXISTS description" in sql for _, sql in conn.log)


def test_fill_dry_run_writes_nothing(tmp_path, no_sleep, fake_upsert, fake_fill):
    handler, _ = _search_handler([[("a", "Agenda: x")]])
    args = _args(tmp_path, "--limit", "0", "--fill-descriptions")
    assert c.run(args, client=_client(handler)) == 0
    assert fake_fill == [] and fake_upsert == [] and not (tmp_path / "resume.json").exists()


def test_fill_stops_when_the_answer_is_for_another_query(tmp_path, no_sleep, fake_fill):
    handler, _ = _search_handler([[("a", "Agenda: x")], [("b", "A parade"), ("c", None)]])
    args = _args(tmp_path, "--limit", "0", "--fill-descriptions", "--apply")
    assert c.run(args, client=_client(handler), conn=_FakeConn()) == 5
    assert fake_fill == ["a"]  # nothing from the wrong page
    assert json.loads((tmp_path / "resume.json").read_text())["cursor"] == "p1"


def test_fill_keeps_its_own_resume_file():
    plain = c.default_resume_file("community_media", date(2025, 1, 1), "movies")
    fill = c.default_resume_file("community_media", date(2025, 1, 1), "movies", True)
    assert fill != plain and fill.name.endswith("_descriptions.json")


def test_fill_updates_held_rows_only_and_skips_empty_descriptions(monkeypatch):
    calls = []

    def fake_execute_values(cur, sql, values, page_size, fetch):
        calls.append((sql, values, fetch))
        return [("a",)]

    import psycopg2.extras

    monkeypatch.setattr(psycopg2.extras, "execute_values", fake_execute_values)
    conn = _FakeConn()
    rows = [c.parse_item({"identifier": "a", "description": "Agenda"}), c.parse_item({"identifier": "b"})]
    assert c.fill_descriptions(conn, rows) == 1
    sql, values, fetch = calls[0]
    assert sql.startswith(f"UPDATE {c.TABLE} ") and "INSERT" not in sql and fetch is True
    assert values == [("a", "Agenda")] and conn.commits == 1
    assert c.fill_descriptions(conn, [rows[1]]) == 0 and len(calls) == 1
