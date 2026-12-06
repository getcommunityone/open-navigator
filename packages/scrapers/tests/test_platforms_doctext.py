"""scrapers.platforms.doctext: portal agenda/minutes text (#2010). No database, no network."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest
from scrapers.platforms import doctext

REPO = Path(__file__).resolve().parents[3]


class _Resp:
    def __init__(self, status: int, body: bytes = b"", ctype: str = "application/pdf") -> None:
        self.status_code = status
        self.content = body
        self.headers = {"content-type": ctype}

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class _FakeClient:
    def __init__(self, responses: dict[str, _Resp]) -> None:
        self.responses = responses
        self.calls: list[str] = []

    def get(self, url: str) -> _Resp:
        self.calls.append(url)
        return self.responses[url]


def test_url_sha256_matches_staging_model_expression() -> None:
    staging = (REPO / "dbt_project/models/staging/stg_platform_meeting_documents.sql").read_text()
    # Our SQL expression is the staging expression (with the staging alias).
    expr = doctext.URL_SHA256_SQL.replace("d.document_url", "document_url")
    assert f"{expr} as url_sha256" in staging
    url = "https://example.legistar.com/View.ashx?M=A&ID=1&GUID=É"
    assert doctext.url_sha256(url) == hashlib.sha256(url.encode("utf-8")).hexdigest()
    assert re.fullmatch(r"[0-9a-f]{64}", doctext.url_sha256(url))
    sql = doctext.build_select_sql()
    assert doctext.URL_SHA256_SQL in sql
    # Same row rule as staging: url present, jurisdiction and date not null.
    assert "m.meeting_date IS NOT NULL" in sql
    assert "nullif(btrim(m.jurisdiction_id), '') IS NOT NULL" in sql
    assert "nullif(btrim(m.agenda_url), '')" in sql and "nullif(btrim(m.minutes_url), '')" in sql


def test_select_skips_done_but_retries_errors() -> None:
    sql = doctext.build_select_sql()
    assert "FROM bronze.bronze_meeting_document_text t" in sql
    assert "t.url_sha256 = k.url_sha256" in sql
    assert "t.extraction_method <> 'error'" in sql
    assert "bronze_meeting_document_text" not in doctext.build_select_sql(skip_done=False)
    assert "m.platform = ANY(%(platforms)s)" in doctext.build_select_sql(with_platforms=True)
    assert "%(platforms)s" not in sql


def test_host_stops_after_403_and_other_hosts_continue() -> None:
    a1, a2, b1 = "https://a.example/1.pdf", "https://a.example/2.pdf", "https://b.example/1.pdf"
    client = _FakeClient({a1: _Resp(403), a2: _Resp(200, b"%PDF"), b1: _Resp(200, b"%PDF")})
    f = doctext.PoliteFetcher(client, min_interval=0, sleep=lambda s: None)
    assert f.get(a1) is None
    assert f.get(a2) is None  # stopped: no request made
    assert client.calls == [a1]
    assert f.get(b1) is not None
    assert f.stopped_hosts == {"a.example": 403}


def test_429_stops_host_and_process_writes_nothing() -> None:
    url = "https://c.example/x.pdf"
    f = doctext.PoliteFetcher(_FakeClient({url: _Resp(429)}), min_interval=0, sleep=lambda s: None)
    doc = doctext.PortalDoc("legistar", "j_1", "1", "AL", url, doctext.url_sha256(url), "agenda",
                            __import__("datetime").date(2026, 1, 1))
    assert doctext.process(doc, f) is None
    assert f.stopped_hosts == {"c.example": 429}


def test_http_error_is_recorded_as_error_and_min_interval_waits() -> None:
    url = "https://d.example/x.pdf"
    waits: list[float] = []
    t = [100.0]
    f = doctext.PoliteFetcher(_FakeClient({url: _Resp(500)}), min_interval=2.0,
                              sleep=waits.append, clock=lambda: t[0])
    doc = doctext.PortalDoc("swagit", "j_1", "1", "AL", url, "x" * 64, "minutes",
                            __import__("datetime").date(2026, 1, 1))
    assert doctext.process(doc, f) == ("", None, "error")
    assert doctext.process(doc, f) == ("", None, "error")
    assert waits == [2.0]  # second request to the same host waited the interval


def test_read_document_sniffs_html_and_unknown() -> None:
    page = "<html><head><title>t</title></head><body><script>x()</script><p>" + "Motion carried. " * 30 + "</p></body></html>"
    text, pages, method = doctext.read_document(_Resp(200, page.encode(), "text/html"))
    assert method == "html_text" and pages is None and "Motion carried." in text and "x()" not in text
    assert doctext.read_document(_Resp(200, b"<html><body>Loading</body></html>", "text/html")) == ("", None, "not_pdf")
    assert doctext.read_document(_Resp(200, b"PK\x03\x04", "application/zip")) == ("", None, "not_pdf")


def test_cli_rejects_unknown_platform() -> None:
    with pytest.raises(SystemExit):
        doctext.main(["--platform", "nope"])


def test_civicclerk_is_an_accepted_platform() -> None:
    assert "civicclerk" in doctext.PLATFORMS


def test_underscore_s3_bucket_is_sent_path_style() -> None:
    import httpx
    from scrapers.platforms import doctext as dt

    u = httpx.URL("https://granicus_production_attachments.s3.amazonaws.com/manassascity/abc.pdf?x=1")
    assert str(dt.s3_path_style(u)) == "https://s3.amazonaws.com/granicus_production_attachments/manassascity/abc.pdf?x=1"
    for other in ("https://mybucket.s3.amazonaws.com/a.pdf", "https://legistar1.granicus.com/a.pdf",
                  "https://s3.amazonaws.com/b_c/a.pdf"):
        assert dt.s3_path_style(httpx.URL(other)) is None


def test_request_hook_rewrites_url_and_host() -> None:
    import httpx
    from scrapers.platforms import doctext as dt

    req = httpx.Request("GET", "https://granicus_production_attachments.s3.amazonaws.com/c/f.pdf")
    dt._rewrite_s3_request(req)
    assert str(req.url) == "https://s3.amazonaws.com/granicus_production_attachments/c/f.pdf"
    assert req.headers["host"] == "s3.amazonaws.com"
