"""GET /api/meeting-documents (#5714): a meeting's own agenda and minutes, apart from the day's other files."""
from __future__ import annotations

from datetime import date

import asyncpg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.routes import documents, jurisdiction_meeting_documents, meeting_official_documents


def _row(kind="agenda", url="https://x.gov/a.pdf", own=True, basis="same_board", source="civicclerk", title="City Council"):
    return {
        "document_type": kind, "document_url": url, "document_title": title, "meeting_date": date(2026, 12, 7),
        "match_basis": basis, "is_this_meeting": own, "source": source,
    }


class _Conn:
    def __init__(self, rows=None, error=None, known=()):
        self.rows, self.error, self.known, self.asked = rows or [], error, set(known), []

    async def fetch(self, sql, *args):
        self.asked.append(args)
        if self.error:
            raise self.error
        return self.rows

    async def fetchval(self, sql, url):
        if "meeting_official_document" in sql and self.error:
            raise self.error
        table = "official" if "meeting_official_document" in sql else "all"
        return url if (table, url) in self.known else None


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        conn = self.conn

        class _Ctx:
            async def __aenter__(self):
                return conn

            async def __aexit__(self, *exc):
                return False

        return _Ctx()


def _client(monkeypatch, conn, *modules):
    async def pool():
        return _Pool(conn)

    app = FastAPI()
    for module in modules or (meeting_official_documents,):
        monkeypatch.setattr(module, "get_db_pool", pool)
        app.include_router(module.router, prefix="/api")
    return TestClient(app, raise_server_exceptions=False)


def test_own_files_and_the_days_other_files_are_apart(monkeypatch):
    conn = _Conn([
        _row(),
        _row("minutes", "https://x.gov/m.pdf"),
        _row(url="https://x.gov/z.pdf", own=False, basis="same_place_and_day", source="legistar", title="Zoning Board"),
    ])
    r = _client(monkeypatch, conn).get("/api/meeting-documents", params={"video_id": "openpublica:6b17"})
    assert r.status_code == 200
    body = r.json()
    assert body["video_id"] == "openpublica:6b17" and conn.asked == [("openpublica:6b17",)]
    assert [(d["document_type"], d["source_label"]) for d in body["documents"]] == [("agenda", "CivicClerk"), ("minutes", "CivicClerk")]
    assert [d["document_title"] for d in body["same_day"]] == ["Zoning Board"]
    assert body["documents"][0]["meeting_date"] == "2026-12-07"


def test_a_file_whose_name_is_unsafe_is_never_listed(monkeypatch):
    conn = _Conn([_row(title="Porn"), _row("minutes", "https://x.gov/m.pdf"), _row(url="https://x.gov/z.pdf", own=False, title="porn")])
    body = _client(monkeypatch, conn).get("/api/meeting-documents", params={"video_id": "abc"}).json()
    assert [d["document_type"] for d in body["documents"]] == ["minutes"] and body["same_day"] == []


def test_a_recording_filed_under_open_publicas_key_is_found_by_its_youtube_id():
    sql = meeting_official_documents._SQL
    assert "FROM meeting_openpublica AS o WHERE o.video_id = $1" in sql and "'openpublica:' || o.meeting_id" in sql
    assert "ORDER BY k.pick, k.key" in sql  # the files under its own key come first


def test_an_unknown_recording_has_empty_lists(monkeypatch):
    r = _client(monkeypatch, _Conn()).get("/api/meeting-documents", params={"video_id": "nothing0000"})
    assert r.status_code == 200 and r.json() == {"video_id": "nothing0000", "documents": [], "same_day": []}


def test_a_database_without_the_table_has_empty_lists(monkeypatch):
    conn = _Conn(error=asyncpg.exceptions.UndefinedTableError("no table"))
    r = _client(monkeypatch, conn).get("/api/meeting-documents", params={"video_id": "abc"})
    assert r.status_code == 200 and r.json()["documents"] == []


def test_a_failed_query_is_a_500_without_its_words(monkeypatch):
    r = _client(monkeypatch, _Conn(error=RuntimeError("secret host"))).get("/api/meeting-documents", params={"video_id": "abc"})
    assert r.status_code == 500 and "secret" not in r.text


@pytest.mark.parametrize(
    ("url", "here"),
    [
        ("https://x.gov/a.pdf", True),
        ("https://x.api.civicclerk.com/v1/Meetings/GetMeetingFileStream(fileId=1,plainText=false)", True),
        ("https://x.gov/AgendaCenter/ViewFile/Agenda/_12072026-1", True),
        ("https://x.gov/files/Agenda.DOCX", False),
        ("https://x.gov/agenda.html?x=1", False),
        ("https://web.archive.org/web/20260101000000if_/https://x.gov/a.pdf", True),
        ("https://web.archive.org/web/20260101000000if_/https://x.gov/DocumentCenter/View/12/Agenda", True),
        ("https://web.archive.org/web/20260101000000/https://x.gov/AgendaCenter/ViewFile/Agenda/_12072026-1?html=true", False),
        ("https://web.archive.org/web/20260101000000/https://x.gov/council-minutes/", False),
        ("https://simbli.eboardsolutions.com/SB_Meetings/ViewMeeting.aspx?S=1&MID=2", False),  # web pages (#5927)
        ("https://meetings.boardbook.org/Public/Agenda/1?meeting=2", False),
        ("https://x.primegov.com/Portal/Meeting?meetingTemplateId=1", False),
        ("https://x.primegov.com/Public/CompiledDocument?meetingTemplateId=1&compileOutputType=1", True),
        ("https://noteboardsolutions.com/a.pdf", True),
    ],
)
def test_word_files_and_web_pages_open_at_the_source(url, here):
    assert meeting_official_documents.opens_here(url) is here


def test_a_file_archive_org_saved_says_so_in_plain_words(monkeypatch):
    """#5880: the reader sees whose file it is and who kept the copy, never the source's code."""
    conn = _Conn([_row(source="web_archive", url="https://web.archive.org/web/20260101000000if_/https://x.gov/a.pdf")])
    doc = _client(monkeypatch, conn).get("/api/meeting-documents", params={"video_id": "abc"}).json()["documents"][0]
    assert doc["source_label"] == "The government's own website, saved by archive.org"
    assert doc["opens_here"] is True


async def _blocked(_url):
    raise documents._BlockedTargetError("stopped here: no test asks the web")


@pytest.mark.parametrize("table", ["all", "official"])
def test_the_viewer_opens_a_file_of_either_table(monkeypatch, table):
    url = "https://x.gov/a.pdf"
    monkeypatch.setattr(documents, "_validate_public_url", _blocked)
    client = _client(monkeypatch, _Conn(known=[(table, url)]), documents)
    # 403 is the next step's answer: the address passed the list of files we serve
    assert client.get("/api/document/proxy", params={"url": url}).status_code == 403


@pytest.mark.parametrize("error", [None, asyncpg.exceptions.UndefinedTableError("no table")])
def test_the_viewer_refuses_any_other_address(monkeypatch, error):
    monkeypatch.setattr(documents, "_validate_public_url", _blocked)
    client = _client(monkeypatch, _Conn(error=error), documents)
    assert client.get("/api/document/proxy", params={"url": "https://evil.example/a.pdf"}).status_code == 404


def test_a_place_can_send_only_its_newest_meetings(monkeypatch):
    rows = [
        {"doc_date": date(2026, 12, d), "body_name": "Council", "document_type": "agenda", "document_url": f"https://x.gov/{d}.pdf",
         "source": "legistar", "event_meeting_id": None, "meeting_title": "City Council"}
        for d in (9, 8, 7)
    ]
    client = _client(monkeypatch, _Conn(rows), jurisdiction_meeting_documents)
    body = client.get("/api/jurisdiction/x_1/meeting-documents", params={"limit": 2}).json()
    assert [m["doc_date"] for m in body["meetings"]] == ["2026-12-09", "2026-12-08"]
    assert (body["meeting_count"], body["document_count"]) == (3, 3)
    assert len(client.get("/api/jurisdiction/x_1/meeting-documents").json()["meetings"]) == 3


def test_a_file_whose_name_is_unsafe_is_not_on_the_towns_list(monkeypatch):
    def row(day, title, board="Council"):
        return {"doc_date": date(2026, 12, day), "body_name": board, "document_type": "agenda", "document_url": f"https://x.gov/{day}.pdf",
                "source": "legistar", "event_meeting_id": None, "meeting_title": title}

    client = _client(monkeypatch, _Conn([row(9, "Porn"), row(8, "City Council"), row(7, None, "porn")]), jurisdiction_meeting_documents)
    body = client.get("/api/jurisdiction/x_1/meeting-documents").json()
    assert [m["body_name"] for m in body["meetings"]] == ["City Council"] and body["document_count"] == 1
