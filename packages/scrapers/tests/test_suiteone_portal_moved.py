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

    with pytest.raises(PortalUnavailableError, match="5 documents in a row"):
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
