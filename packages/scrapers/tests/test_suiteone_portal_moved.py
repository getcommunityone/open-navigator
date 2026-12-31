"""A retired SuiteOne portal is reported as moved, and doctext stops early (#394)."""

from __future__ import annotations

import sys
import types

import httpx
import pytest
from scrapers.suiteone import doctext, portal
from scrapers.suiteone.portal import (
    PortalMovedError,
    PortalUnavailableError,
    ensure_same_host,
)

PORTAL = "https://tuscaloosaal.suiteonemedia.com/"


def _resp(final_url: str, status: int = 200) -> httpx.Response:
    return httpx.Response(
        status, request=httpx.Request("GET", final_url), text="<html></html>"
    )


def test_redirect_off_host_is_portal_moved():
    with pytest.raises(
        PortalMovedError, match="redirected off its host to https://getsuiteone.com"
    ):
        ensure_same_host(_resp("https://getsuiteone.com/", 403), PORTAL)


def test_same_host_and_www_difference_are_not_moves():
    ensure_same_host(_resp(PORTAL + "Home/Index"), PORTAL)
    ensure_same_host(
        _resp("https://www.example.gov/agenda"), "https://example.gov/agenda"
    )


def test_fetch_listing_raises_moved_not_raw_403(monkeypatch):
    monkeypatch.setattr(
        portal,
        "get_with_direct_fallback",
        lambda client, url: _resp("https://getsuiteone.com/", 403),
    )
    with pytest.raises(PortalMovedError):
        portal.fetch_listing(PORTAL)


class _FakeCursor:
    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.conn.executed.append(sql)

    def fetchall(self):
        return self.conn.rows

    def fetchone(self):
        return None

    def close(self):
        pass


class _FakeConn:
    def __init__(self, rows):
        self.rows = rows
        self.executed: list[str] = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def cursor(self):
        return _FakeCursor(self)

    def close(self):
        pass


def test_doctext_stops_at_first_moved_document_and_writes_nothing(monkeypatch):
    rows = [
        (
            f"{PORTAL}event/GetAgendaFile/Agenda?aid={n}",
            f"{n:064d}",
            "agenda",
            None,
            "0177256",
            "AL",
        )
        for n in range(5)
    ]
    conn = _FakeConn(rows)
    monkeypatch.setitem(
        sys.modules, "psycopg2", types.SimpleNamespace(connect=lambda dsn: conn)
    )
    calls: list[str] = []

    def fake_get(client, url):
        calls.append(url)
        return _resp("https://getsuiteone.com/", 403)

    monkeypatch.setattr(doctext, "get_with_direct_fallback", fake_get)

    with pytest.raises(PortalMovedError):
        doctext.extract(
            "tuscaloosa_0177256",
            doc_types=["agenda"],
            dsn="x",
            limit=None,
            sleep=0,
            dry_run=False,
        )
    assert len(calls) == 1  # one request, not one per document
    assert not any(
        "INSERT INTO" in sql for sql in conn.executed
    )  # no 'error' rows written


def test_doctext_main_exits_2_with_clear_error(monkeypatch):
    monkeypatch.setattr(doctext, "_resolve_dsn", lambda: "x")

    def boom(*a, **k):
        raise PortalMovedError("SuiteOne portal moved")

    monkeypatch.setattr(doctext, "extract", boom)
    assert doctext.main(["--jurisdiction-id", "tuscaloosa_0177256"]) == 2


def test_doctext_stops_after_consecutive_server_errors(monkeypatch):
    """A retired portal can answer 500 on its own host; stop after a short run of failures."""
    rows = [
        (
            f"{PORTAL}event/GetAgendaFile/Agenda?aid={n}",
            f"{n:064d}",
            "agenda",
            None,
            "0177256",
            "AL",
        )
        for n in range(10)
    ]
    conn = _FakeConn(rows)
    monkeypatch.setitem(
        sys.modules, "psycopg2", types.SimpleNamespace(connect=lambda dsn: conn)
    )
    calls: list[str] = []

    def fake_get(client, url):
        calls.append(url)
        return _resp(url, 500)

    monkeypatch.setattr(doctext, "get_with_direct_fallback", fake_get)

    with pytest.raises(
        PortalUnavailableError,
        match="5 downloads in a row from tuscaloosaal.suiteonemedia.com",
    ):
        doctext.extract(
            "tuscaloosa_0177256",
            doc_types=["agenda"],
            dsn="x",
            limit=None,
            sleep=0,
            dry_run=False,
        )
    assert len(calls) == doctext.MAX_CONSECUTIVE_FAILURES


def test_scrape_cli_reports_server_error_cleanly(monkeypatch):
    from scrapers.suiteone import scrape

    def boom(url):
        r = _resp(url, 500)
        raise httpx.HTTPStatusError("500", request=r.request, response=r)

    monkeypatch.setattr(scrape, "scrape_portal", boom)
    rc = scrape.main(
        [
            "--portal-url",
            PORTAL,
            "--jurisdiction-id",
            "tuscaloosa_0177256",
            "--state",
            "AL",
            "--homepage-url",
            "https://www.tuscaloosa.com",
            "--dry-run",
        ]
    )
    assert rc == 2


def _pdf_resp(url: str) -> httpx.Response:
    return httpx.Response(
        200,
        request=httpx.Request("GET", url),
        headers={"content-type": "application/pdf"},
        content=b"%PDF-1.4 not really a pdf",
    )


def _extract_rows(n: int, base: str = PORTAL):
    return [
        (
            f"{base}event/GetAgendaFile/Agenda?aid={i}",
            f"{i:064d}",
            "agenda",
            None,
            "0177256",
            "AL",
        )
        for i in range(n)
    ]


def _run_extract(monkeypatch, rows, fake_get, **patches):
    conn = _FakeConn(rows)
    monkeypatch.setitem(
        sys.modules, "psycopg2", types.SimpleNamespace(connect=lambda dsn: conn)
    )
    monkeypatch.setattr(doctext, "get_with_direct_fallback", fake_get)
    for name, value in patches.items():
        monkeypatch.setattr(doctext, name, value)
    result = doctext.extract(
        "tuscaloosa_0177256",
        doc_types=["agenda"],
        dsn="x",
        limit=None,
        sleep=0,
        dry_run=True,
    )
    return result


def test_corrupt_pdfs_do_not_trip_the_breaker(monkeypatch):
    def broken_parse(content):
        raise ValueError("cannot open broken document")

    extracted, with_text = _run_extract(
        monkeypatch,
        _extract_rows(10),
        lambda c, url: _pdf_resp(url),
        extract_pdf_text=broken_parse,
    )
    assert extracted == 10  # every row processed; parse errors aren't download failures


def test_html_where_a_pdf_should_be_trips_the_breaker(monkeypatch):
    """A same-host stub page answering 200 HTML for every link counts as a failed download."""
    calls: list[str] = []

    def fake_get(client, url):
        calls.append(url)
        return _resp(url, 200)

    with pytest.raises(PortalUnavailableError):
        _run_extract(monkeypatch, _extract_rows(10), fake_get)
    assert len(calls) == doctext.MAX_CONSECUTIVE_FAILURES


def test_ocr_pass_ignores_redirects_and_mixed_host_failures_from_other_sources(
    monkeypatch,
):
    """The OCR pass reads every source in the shared table; only SuiteOne links get the host check."""
    rows = []
    for i in range(10):
        host = f"https://town{i}.example.gov/agenda.pdf"  # 10 different hosts
        rows.append((host, f"{i:064d}", "agenda", None))
    conn = _FakeConn(rows)
    monkeypatch.setitem(
        sys.modules, "psycopg2", types.SimpleNamespace(connect=lambda dsn: conn)
    )

    def fake_get(client, url):
        if url.startswith("https://town0."):
            return _pdf_resp(
                "https://cdn.vendor.com/file.pdf"
            )  # legit off-host redirect
        return _resp(url, 404)

    monkeypatch.setattr(doctext, "get_with_direct_fallback", fake_get)
    monkeypatch.setattr(doctext, "ocr_pdf_text", lambda content, **k: ("text", 1))
    processed, recovered = doctext.run_ocr(
        "x", dsn="x", limit=None, sleep=0, dpi=200, max_pages=1, dry_run=True
    )
    assert (processed, recovered) == (10, 1)
