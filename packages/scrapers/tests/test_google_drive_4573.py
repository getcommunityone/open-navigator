"""Public Google Drive folder reader (#4573). Strictly offline: mocked HTTP and mocked DB only."""

from __future__ import annotations

import json
import random
import sys
import types
from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest
from loguru import logger

from scrapers.platforms import google_drive as gd
from scrapers.platforms.store import MEETING_COLS, PORTAL_COLS, meeting_row, portal_row

TODAY = date(2026, 12, 18)
FOLDER_ID = "1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs"
FOLDER_ID_2 = "2CyiNWt1YSB6oGNeLwCeCakhmVVrqumct"
FAKE_KEY = "fake-drive-key-for-unit-tests-only-0000"


def _file(
    fid: str,
    name: str,
    *,
    mime_type: str = "application/pdf",
    web_view_link: str | None = None,
    modified_time: str = "2026-12-01T15:30:00Z",
    size: str = "12345",
) -> dict[str, Any]:
    obj: dict[str, Any] = {
        "id": fid,
        "name": name,
        "mimeType": mime_type,
        "modifiedTime": modified_time,
        "size": size,
    }
    if web_view_link is not None:
        obj["webViewLink"] = web_view_link
    else:
        obj["webViewLink"] = f"https://drive.google.com/file/d/{fid}/view?usp=drivesdk"
    return obj


def _client_for(handler, **kw) -> gd.DriveClient:
    transport = httpx.MockTransport(handler)
    http_client = httpx.Client(transport=transport)
    return gd.DriveClient(FAKE_KEY, client=http_client, min_interval_s=0.0, **kw)


# --------------------------------------------------------------------------------------------- URL extraction


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (f"https://drive.google.com/drive/folders/{FOLDER_ID}", FOLDER_ID),
        (f"https://drive.google.com/drive/folders/{FOLDER_ID}/", FOLDER_ID),
        (f"https://drive.google.com/drive/folders/{FOLDER_ID}?usp=sharing", FOLDER_ID),
        (f"https://www.drive.google.com/drive/u/0/folders/{FOLDER_ID}?usp=drive_link", FOLDER_ID),
        (f"https://drive.google.com/drive/u/1/mobile/folders/{FOLDER_ID}", FOLDER_ID),
        (f"https://drive.google.com/drive/mobile/folders/{FOLDER_ID}", FOLDER_ID),
        (f"https://drive.google.com/open?id={FOLDER_ID}", FOLDER_ID),
        (f"https://drive.google.com/folderview?id={FOLDER_ID}&usp=sharing", FOLDER_ID),
        (f"https://drive.google.com/embeddedfolderview?id={FOLDER_ID}#list", FOLDER_ID),
        # Non-folder URLs and non-Drive hosts must return None.
        (f"https://drive.google.com/file/d/{FOLDER_ID}/view", None),
        (f"https://docs.google.com/document/d/{FOLDER_ID}/edit", None),
        (f"https://example.gov/drive/folders/{FOLDER_ID}", None),
        ("https://drive.google.com/drive/folders/abc", None),
        ("https://drive.google.com/open", None),
        ("", None),
        (None, None),
    ],
)
def test_extract_folder_id(url, expected):
    assert gd.extract_folder_id(url) == expected


# --------------------------------------------------------------------------------------------- API key safety


def test_resolve_api_key_reads_env_and_fails_clearly_when_missing(monkeypatch):
    monkeypatch.delenv("GOOGLE_DRIVE_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GOOGLE_DRIVE_API_KEY"):
        gd.resolve_api_key()
    monkeypatch.setenv("GOOGLE_DRIVE_API_KEY", "   ")
    with pytest.raises(RuntimeError, match="GOOGLE_DRIVE_API_KEY"):
        gd.resolve_api_key()
    monkeypatch.setenv("GOOGLE_DRIVE_API_KEY", f"  {FAKE_KEY}  ")
    assert gd.resolve_api_key() == FAKE_KEY


def test_redact_secret_removes_raw_and_encoded_key():
    key = "test+key/secret=123"
    assert key not in gd._redact_secret(f"error with {key}", key)
    assert "test%2Bkey%2Fsecret%3D123" not in gd._redact_secret("url=test%2Bkey%2Fsecret%3D123", key)


# --------------------------------------------------------------------------------------------- filename parsing


@pytest.mark.parametrize(
    ("name", "expected_kind", "expected_date"),
    [
        ("City Council Agenda 2026-12-02.pdf", "agenda", date(2026, 12, 2)),
        ("Planning_Commission_MINUTES_12-02-2026.pdf", "minutes", date(2026, 12, 2)),
        ("Board of Commissioners Agenda 12.02.2026.pdf", "agenda", date(2026, 12, 2)),
        ("Town Council Regular Minutes - December 2, 2026.docx", "minutes", date(2026, 12, 2)),
        ("Selectboard Agenda Sept. 9, 2026", "agenda", date(2026, 9, 9)),
        ("Agenda_20261202.pdf", "agenda", date(2026, 12, 2)),
        ("Minutes_12022026.pdf", "minutes", date(2026, 12, 2)),
        ("Agenda and Minutes 2026-12-02.pdf", "agenda", date(2026, 12, 2)),
        # Filtered out: wrong kind, time expression, undated, or date range.
        ("Annual Budget Report 2026-12-02.pdf", None, date(2026, 12, 2)),
        ("Call within 10 minutes 2026-12-02.pdf", None, date(2026, 12, 2)),
        ("City Council Agenda Template.pdf", "agenda", None),
        ("Minutes 2026-01-07 to 2026-02-04.pdf", "minutes", None),
    ],
)
def test_filename_kind_and_date_parsing(name, expected_kind, expected_date):
    assert gd.document_kind(name) == expected_kind
    assert gd.meeting_date_from_name(name) == expected_date


@pytest.mark.parametrize(
    ("name", "expected_body", "expected_slug"),
    [
        ("City Council Agenda 2026-12-02.pdf", "City Council", "city-council"),
        ("Planning_Commission_Minutes_12.02.2026.pdf", "Planning Commission", "planning-commission"),
        ("Board of Commissioners Agenda 2026-12-02.pdf", "Board Of Commissioners", "board-of-commissioners"),
        ("Agenda 2026-12-02.pdf", None, "meeting"),
    ],
)
def test_body_from_name_and_slug(name, expected_body, expected_slug):
    body = gd.body_from_name(name)
    assert body == expected_body
    assert gd.body_slug(body) == expected_slug


# --------------------------------------------------------------------------------------------- grouping / store


def test_meetings_from_files_groups_by_body_and_date_and_matches_store():
    files = [
        _file("f1", "City Council Agenda 2026-12-02.pdf", modified_time="2026-11-30T10:00:00Z"),
        _file("f2", "City Council Minutes 12-02-2026.pdf", modified_time="2026-12-05T18:00:00Z"),
        _file("f3", "Planning Commission Agenda 12.02.2026.pdf"),
        _file("f4", "Agenda December 10, 2026.pdf"),
        _file("f5", "Minutes December 10, 2026.pdf"),
        _file("f6", "Budget 2026-12-02.pdf"),  # dropped: not agenda/minutes
        _file("f7", "Agenda Template.pdf"),  # dropped: undated
        _file("f8", "Agenda 2035-01-01.pdf"),  # dropped: too far ahead
        _file("f9", "2026 Meetings", mime_type=gd.FOLDER_MIME),  # subfolder skipped
        _file("f1", "City Council Agenda 2026-12-02.pdf"),  # duplicate id ignored
    ]
    meetings, stats = gd.meetings_from_files(
        files,
        folder_id=FOLDER_ID,
        jurisdiction_id="oakridge_01001",
        state_code="AL",
        today=TODAY,
    )
    assert stats == {
        "files_listed": 9,
        "subfolders_skipped": 1,
        "files_kept": 5,
        "files_dropped": 3,
    }
    by_uid = {m.meeting_uid: m for m in meetings}
    assert set(by_uid) == {
        f"{FOLDER_ID}:2026-12-02:city-council",
        f"{FOLDER_ID}:2026-12-02:planning-commission",
        f"{FOLDER_ID}:2026-12-10:meeting",
    }
    cc = by_uid[f"{FOLDER_ID}:2026-12-02:city-council"]
    assert cc.platform == "google_drive"
    assert cc.portal == f"drive.google.com/drive/folders/{FOLDER_ID}"
    assert cc.detail_url == f"https://drive.google.com/drive/folders/{FOLDER_ID}"
    assert cc.agenda_url == "https://drive.google.com/file/d/f1/view?usp=drivesdk"
    assert cc.minutes_url == "https://drive.google.com/file/d/f2/view?usp=drivesdk"
    assert cc.source_modified_at == datetime(2026, 12, 5, 18, 0, tzinfo=UTC)
    assert cc.transcription_status == "no_video"

    # Verify compatibility with platforms/store.py row builders.
    now = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
    m_row = meeting_row(cc, now)
    assert len(m_row) == len(MEETING_COLS)
    assert m_row[0] == "google_drive"
    assert m_row[1] == f"{FOLDER_ID}:2026-12-02:city-council"
    assert json.loads(m_row[MEETING_COLS.index("raw")])["folder_id"] == FOLDER_ID

    portal = gd.PortalResult(
        platform=gd.PLATFORM,
        portal=cc.portal,
        portal_url=cc.detail_url,
        jurisdiction_id="oakridge_01001",
        state_code="AL",
        found_via=gd.FOUND_VIA,
        meetings=meetings,
    )
    assert len(portal_row(portal, now)) == len(PORTAL_COLS)


def test_duplicate_kind_gets_file_id_suffix_and_is_order_independent():
    files = [
        _file("a_orig", "City Council Agenda 2026-12-02.pdf"),
        _file("a_rev", "City Council Amended Agenda 2026-12-02.pdf"),
        _file("m_one", "City Council Minutes 2026-12-02.pdf"),
    ]
    base_ms, _ = gd.meetings_from_files(files, folder_id=FOLDER_ID, today=TODAY)
    expected = [(m.meeting_uid, m.agenda_url, m.minutes_url) for m in base_ms]
    assert len(expected) == 2
    assert expected[0][0] == f"{FOLDER_ID}:2026-12-02:city-council"
    assert expected[1][0] == f"{FOLDER_ID}:2026-12-02:city-council:a_rev"

    for seed in range(5):
        shuffled = files[:]
        random.Random(seed).shuffle(shuffled)
        got, _ = gd.meetings_from_files(shuffled, folder_id=FOLDER_ID, today=TODAY)
        assert [(m.meeting_uid, m.agenda_url, m.minutes_url) for m in got] == expected


def test_since_filter_and_fallback_file_url():
    old_file = _file("old1", "Agenda 2024-01-10.pdf")
    new_file = {"id": "new1", "name": "Agenda 2026-12-01.pdf", "mimeType": "application/pdf"}
    ms, stats = gd.meetings_from_files(
        [old_file, new_file], folder_id=FOLDER_ID, since=date(2026, 1, 1), today=TODAY
    )
    assert stats["files_kept"] == 1 and stats["files_dropped"] == 1
    assert ms[0].agenda_url == "https://drive.google.com/file/d/new1/view"


# --------------------------------------------------------------------------------------------- DriveClient HTTP


def test_drive_client_paginates_uses_header_key_and_identifies_open_navigator():
    seen_requests: list[httpx.Request] = []
    sleeps: list[float] = []
    now = [100.0]

    def clock() -> float:
        return now[0]

    def sleep(secs: float) -> None:
        sleeps.append(secs)
        now[0] += secs

    def handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append(request)
        if request.url.params.get("pageToken") == "tok-2":
            return httpx.Response(200, json={"files": [_file("f2", "Minutes 2026-12-02.pdf")]})
        return httpx.Response(
            200,
            json={"files": [_file("f1", "Agenda 2026-12-02.pdf")], "nextPageToken": "tok-2"},
        )

    transport = httpx.MockTransport(handler)
    client = gd.DriveClient(
        FAKE_KEY,
        client=httpx.Client(transport=transport),
        min_interval_s=1.5,
        sleep=sleep,
        clock=clock,
    )
    outcome = client.list_folder_files(FOLDER_ID)
    assert outcome.status == "ok"
    assert outcome.requests_made == 2
    assert [f["id"] for f in outcome.files] == ["f1", "f2"]
    assert sleeps == [1.5]
    for req in seen_requests:
        assert "open-navigator" in req.headers["user-agent"].lower()
        assert req.headers["x-goog-api-key"] == FAKE_KEY
        assert "key" not in req.url.params  # API key stays out of URLs and HTTP logs
        assert f"'{FOLDER_ID}' in parents" in req.url.params["q"]


def test_drive_client_stops_on_repeated_page_token_and_max_pages():
    def loop_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"files": [_file("f1", "Agenda 2026-12-02.pdf")], "nextPageToken": "same"})

    out = _client_for(loop_handler).list_folder_files(FOLDER_ID)
    assert out.status == "ok" and out.truncated is True and out.requests_made == 2

    def endless_handler(request: httpx.Request) -> httpx.Response:
        tok = request.url.params.get("pageToken") or "0"
        return httpx.Response(200, json={"files": [], "nextPageToken": f"next-{int(tok.split('-')[-1]) + 1}"})

    out2 = _client_for(endless_handler, max_pages=3).list_folder_files(FOLDER_ID)
    assert out2.status == "ok" and out2.truncated is True and out2.requests_made == 3


@pytest.mark.parametrize(
    ("status_code", "json_body", "expected_status"),
    [
        (401, {"error": {"message": "Login required", "errors": [{"reason": "authError"}]}}, "access_denied"),
        (
            403,
            {"error": {"message": "Insufficient permissions", "errors": [{"reason": "insufficientFilePermissions"}]}},
            "access_denied",
        ),
        (404, {"error": {"message": "File not found", "errors": [{"reason": "notFound"}]}}, "not_found"),
        (
            403,
            {"error": {"message": f"API key not valid: {FAKE_KEY}", "errors": [{"reason": "keyInvalid"}]}},
            "fatal_error",
        ),
        (
            403,
            {"error": {"message": "Daily limit exceeded", "errors": [{"reason": "dailyLimitExceeded"}]}},
            "fatal_error",
        ),
        (429, {"error": {"message": "Too many requests", "errors": [{"reason": "rateLimitExceeded"}]}}, "rate_limited"),
        (500, {"error": {"message": "Backend error"}}, "error"),
    ],
)
def test_drive_client_error_classification_and_key_redaction(status_code, json_body, expected_status):
    headers = {"Retry-After": "60"} if status_code == 429 else {}
    client = _client_for(lambda req: httpx.Response(status_code, json=json_body, headers=headers))
    out = client.list_folder_files(FOLDER_ID)
    assert out.status == expected_status
    assert FAKE_KEY not in (out.detail or "")
    if status_code == 429:
        assert out.retry_after == "60"
        assert "Retry-After: 60" in (out.detail or "")


def test_drive_client_treats_html_login_wall_as_access_denied():
    html = "<html><body>Sign in to continue to accounts.google.com</body></html>"
    client = _client_for(lambda req: httpx.Response(200, text=html, headers={"content-type": "text/html"}))
    out = client.list_folder_files(FOLDER_ID)
    assert out.status == "access_denied"


def test_drive_client_handles_network_and_bad_json_errors():
    def timeout_handler(req):
        raise httpx.ConnectTimeout(f"timeout with {FAKE_KEY}")

    out = _client_for(timeout_handler).list_folder_files(FOLDER_ID)
    assert out.status == "error" and FAKE_KEY not in (out.detail or "")

    out2 = _client_for(lambda req: httpx.Response(200, text="not json")).list_folder_files(FOLDER_ID)
    assert out2.status == "error"

    out3 = _client_for(lambda req: httpx.Response(200, json={"unexpected": []})).list_folder_files(FOLDER_ID)
    assert out3.status == "error"


# --------------------------------------------------------------------------------------------- run_sources


def test_run_sources_skips_access_errors_and_stops_cleanly_on_429():
    f_denied = "1DeniedFolderAAAAAAAAA"
    f_missing = "2MissingFolderBBBBBBBB"
    f_rate = "3RateLimitedFolderCCCC"
    f_after = "4NeverRequestedDDDDEEE"
    called: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        q = req.url.params["q"]
        for fid in (f_denied, f_missing, f_rate, f_after):
            if fid in q:
                called.append(fid)
                if fid == f_denied:
                    return httpx.Response(403, json={"error": {"errors": [{"reason": "insufficientFilePermissions"}]}})
                if fid == f_missing:
                    return httpx.Response(404, json={"error": {"errors": [{"reason": "notFound"}]}})
                if fid == f_rate:
                    return httpx.Response(429, json={"error": {"message": "slow down"}}, headers={"Retry-After": "30"})
        return httpx.Response(200, json={"files": []})

    sources = [
        gd.FolderSource(f_denied, f"https://drive.google.com/drive/folders/{f_denied}", "j1", "AL"),
        gd.FolderSource(f_missing, f"https://drive.google.com/drive/folders/{f_missing}", "j2", "GA"),
        gd.FolderSource(f_rate, f"https://drive.google.com/drive/folders/{f_rate}", "j3", "OH"),
        gd.FolderSource(f_after, f"https://drive.google.com/drive/folders/{f_after}", "j4", "TX"),
    ]
    written: list[str] = []

    class FakeStore:
        def write_portal(self, res):
            written.append(res.portal)

    summary, results = gd.run_sources(
        sources, _client_for(handler), store=FakeStore(), apply=True, today=TODAY, non_folder_links_skipped=2
    )
    assert called == [f_denied, f_missing, f_rate]  # never touched f_after after 429
    assert len(results) == 3
    assert summary["folders_total"] == 4
    assert summary["folders_processed"] == 3
    assert summary["folders_skipped_access"] == 1
    assert summary["folders_not_found"] == 1
    assert summary["folders_rate_limited"] == 1
    assert summary["non_folder_links_skipped"] == 2
    assert summary["api_requests"] == 3
    assert summary["stopped_reason"] and "rate_limited" in summary["stopped_reason"]
    # 429 is not written as a permanent portal failure; skipped folders are recorded.
    assert len(written) == 2


def test_run_sources_dry_run_does_not_write_and_stops_on_fatal_key_error():
    called = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal called
        called += 1
        return httpx.Response(403, json={"error": {"errors": [{"reason": "keyInvalid"}], "message": "bad key"}})

    sources = [
        gd.FolderSource(FOLDER_ID, gd.portal_url(FOLDER_ID), "j1", "AL"),
        gd.FolderSource(FOLDER_ID_2, gd.portal_url(FOLDER_ID_2), "j2", "GA"),
    ]

    class ExplodingStore:
        def write_portal(self, res):
            raise AssertionError("dry run must not write to store")

    summary, _ = gd.run_sources(sources, _client_for(handler), store=ExplodingStore(), apply=False, today=TODAY)
    assert called == 1
    assert summary["folders_fatal_error"] == 1
    assert summary["applied"] is False
    assert summary["stopped_reason"] and "fatal_error" in summary["stopped_reason"]


# --------------------------------------------------------------------------------------------- load_folder_sources


def test_load_folder_sources_filters_dedupes_and_limits(monkeypatch):
    executed: list[str] = []
    rows = [
        ("j1", "AL", f"https://drive.google.com/drive/folders/{FOLDER_ID}"),
        ("j1", "AL", f"https://drive.google.com/drive/u/0/folders/{FOLDER_ID}?usp=sharing"),  # dup folder
        ("j1", "AL", f"https://drive.google.com/file/d/{FOLDER_ID}/view"),  # non-folder skipped
        ("j2", "GA", f"https://drive.google.com/open?id={FOLDER_ID_2}"),
        ("j3", "OH", "https://drive.google.com/folderview?id=3ThirdFolderEEEEEEE"),
    ]

    class FakeCursor:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def execute(self, sql):
            executed.append(sql)

        def fetchall(self):
            return rows

    class FakeConn:
        def set_session(self, readonly=False):
            assert readonly is True

        def cursor(self):
            return FakeCursor()

        def close(self):
            pass

    fake_pg = types.SimpleNamespace(connect=lambda dsn: FakeConn())
    monkeypatch.setitem(sys.modules, "psycopg2", fake_pg)

    sources, non_folder = gd.load_folder_sources(limit=2, dsn="postgresql://fake/test")
    assert len(executed) == 1
    assert "kind = 'meeting_documents'" in executed[0]
    assert "drive\\.google\\.com" in executed[0]
    assert non_folder == 1
    assert [(s.jurisdiction_id, s.folder_id) for s in sources] == [
        ("j1", FOLDER_ID),
        ("j2", FOLDER_ID_2),
    ]


# --------------------------------------------------------------------------------------------- CLI


def test_main_returns_2_without_api_key(monkeypatch):
    monkeypatch.delenv("GOOGLE_DRIVE_API_KEY", raising=False)
    monkeypatch.setattr(gd, "load_folder_sources", lambda **kw: (_ for _ in ()).throw(AssertionError("should not query DB")))
    assert gd.main(["--limit", "5"]) == 2


def test_main_dry_run_never_logs_api_key_or_opens_store(monkeypatch):
    monkeypatch.setenv("GOOGLE_DRIVE_API_KEY", FAKE_KEY)
    monkeypatch.setattr(
        gd,
        "load_folder_sources",
        lambda **kw: ([gd.FolderSource(FOLDER_ID, gd.portal_url(FOLDER_ID), "j1", "AL")], 0),
    )

    class FakeDriveClient:
        def __init__(self, api_key, **kw):
            assert api_key == FAKE_KEY

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def list_folder_files(self, folder_id):
            return gd.FolderListOutcome(
                status="fatal_error",
                requests_made=1,
                detail=gd._redact_secret(f"bad key {FAKE_KEY}", FAKE_KEY),
            )

    monkeypatch.setattr(gd, "DriveClient", FakeDriveClient)

    captured: list[str] = []
    sink_id = logger.add(lambda msg: captured.append(str(msg)))
    try:
        rc = gd.main(["--limit", "1"])
    finally:
        logger.remove(sink_id)

    assert rc == 0
    assert all(FAKE_KEY not in line for line in captured)
