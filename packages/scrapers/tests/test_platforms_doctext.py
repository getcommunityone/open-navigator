"""scrapers.platforms.doctext: portal agenda/minutes text (#2010). No database, no network."""
from __future__ import annotations

import hashlib
import itertools
import re
import threading
import time
from collections import Counter
from datetime import date
from pathlib import Path

import httpx
import pytest
from scrapers.platforms import doctext

REPO = Path(__file__).resolve().parents[3]


class _Resp:
    def __init__(
        self,
        status: int,
        body: bytes = b"",
        ctype: str = "application/pdf",
        headers: dict[str, str] | None = None,
    ) -> None:
        self.status_code = status
        self.content = body
        self.headers = {"content-type": ctype, **(headers or {})}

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
    assert doctext.process(doc, f)[:3] == ("", None, "error")
    assert doctext.process(doc, f)[:3] == ("", None, "error")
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


@pytest.mark.parametrize(
    ("src", "expected"),
    [
        (
            "https://granicus_production_attachments.s3.amazonaws.com/manassascity/abc.pdf",
            "https://s3.amazonaws.com/granicus_production_attachments/manassascity/abc.pdf",
        ),
        (
            "https://granicus_production_attachments.s3.amazonaws.com/pwcgov/doc.html?v=1#top",
            "https://s3.amazonaws.com/granicus_production_attachments/pwcgov/doc.html?v=1#top",
        ),
        (
            "https://my_bucket.s3.us-east-1.amazonaws.com/a/b.pdf",
            "https://s3.us-east-1.amazonaws.com/my_bucket/a/b.pdf",
        ),
        (
            "https://my_bucket.s3-us-west-2.amazonaws.com/a/b.pdf",
            "https://s3-us-west-2.amazonaws.com/my_bucket/a/b.pdf",
        ),
        (
            "HTTPS://Granicus_Bucket.S3.AmazonAWS.com:443",
            "https://s3.amazonaws.com:443/granicus_bucket/",
        ),
        # Untouched cases: no underscore, already path-style, accelerate, non-S3, spoofed suffix.
        (
            "https://normal-bucket.s3.amazonaws.com/a/b.pdf",
            "https://normal-bucket.s3.amazonaws.com/a/b.pdf",
        ),
        (
            "https://s3.amazonaws.com/granicus_production_attachments/a/b.pdf",
            "https://s3.amazonaws.com/granicus_production_attachments/a/b.pdf",
        ),
        (
            "https://my_bucket.s3-accelerate.amazonaws.com/a/b.pdf",
            "https://my_bucket.s3-accelerate.amazonaws.com/a/b.pdf",
        ),
        (
            "https://manassascity.granicus.com/AgendaViewer.php?view_id=1&clip_id=2230",
            "https://manassascity.granicus.com/AgendaViewer.php?view_id=1&clip_id=2230",
        ),
        (
            "https://has_underscore.example.com/file.pdf",
            "https://has_underscore.example.com/file.pdf",
        ),
        (
            "https://granicus_bucket.s3.amazonaws.com.evil.example/file.pdf",
            "https://granicus_bucket.s3.amazonaws.com.evil.example/file.pdf",
        ),
    ],
)
def test_rewrite_s3_underscore_url(src: str, expected: str) -> None:
    assert doctext.rewrite_s3_underscore_url(src) == expected


def test_polite_fetcher_rewrites_granicus_s3_redirect_and_preserves_doc_key() -> None:
    origin = "https://manassascity.granicus.com/AgendaViewer.php?view_id=1&clip_id=2230"
    bad_s3 = "https://granicus_production_attachments.s3.amazonaws.com/manassascity/8b5b.html"
    good_s3 = "https://s3.amazonaws.com/granicus_production_attachments/manassascity/8b5b.html"
    html = ("<html><body><p>" + "Council agenda item. " * 25 + "</p></body></html>").encode()
    client = _FakeClient({
        origin: _Resp(302, headers={"location": bad_s3}),
        good_s3: _Resp(200, html, "text/html"),
    })
    f = doctext.PoliteFetcher(client, min_interval=0, sleep=lambda s: None)
    doc = doctext.PortalDoc(
        "granicus", "manassas_5148952", "5148952", "VA", origin, doctext.url_sha256(origin),
        "agenda", __import__("datetime").date(2026, 12, 1),
    )
    res = doctext.process(doc, f)
    assert res is not None
    text, pages, method, _stamp = res
    assert method == "html_text" and pages is None and "Council agenda item." in text
    assert client.calls == [origin, good_s3]
    # Stored key still uses the original Granicus URL.
    assert doc.url == origin
    assert doc.url_sha256 == doctext.url_sha256(origin)


def test_polite_fetcher_follows_relative_redirect_and_caps_loops() -> None:
    start = "https://portal.example/agenda?id=1"
    hop = "https://portal.example/files/agenda.html"
    html = ("<html><body><p>" + "Minutes approved. " * 25 + "</p></body></html>").encode()
    client = _FakeClient({
        start: _Resp(302, headers={"location": "/files/agenda.html"}),
        hop: _Resp(200, html, "text/html"),
    })
    f = doctext.PoliteFetcher(client, min_interval=0, sleep=lambda s: None)
    resp = f.get(start)
    assert resp is not None and resp.status_code == 200
    assert client.calls == [start, hop]

    loop_url = "https://loop.example/a"
    loop_client = _FakeClient({loop_url: _Resp(302, headers={"location": loop_url})})
    loop_f = doctext.PoliteFetcher(loop_client, min_interval=0, sleep=lambda s: None)
    with pytest.raises(httpx.TooManyRedirects):
        loop_f.get(loop_url)
    assert len(loop_client.calls) == doctext.MAX_REDIRECTS + 1

    loop_client2 = _FakeClient({loop_url: _Resp(302, headers={"location": loop_url})})
    loop_f2 = doctext.PoliteFetcher(loop_client2, min_interval=0, sleep=lambda s: None)
    doc = doctext.PortalDoc(
        "granicus", "j_1", "1", "VA", loop_url, "a" * 64, "agenda",
        __import__("datetime").date(2026, 12, 1),
    )
    assert doctext.process(doc, loop_f2)[:3] == ("", None, "error")


def test_polite_fetcher_missing_location_and_redirect_hop_429() -> None:
    no_loc = "https://portal.example/missing-loc"
    client = _FakeClient({no_loc: _Resp(302)})
    f = doctext.PoliteFetcher(client, min_interval=0, sleep=lambda s: None)
    resp = f.get(no_loc)
    assert resp is not None and resp.status_code == 302

    a = "https://city-a.example/agenda"
    b = "https://city-b.example/agenda"
    cdn = "https://cdn.example/file.pdf"
    c2 = _FakeClient({
        a: _Resp(302, headers={"location": cdn}),
        b: _Resp(302, headers={"location": cdn}),
        cdn: _Resp(429),
    })
    f2 = doctext.PoliteFetcher(c2, min_interval=0, sleep=lambda s: None)
    assert f2.get(a) is None
    assert f2.stopped_hosts == {"cdn.example": 429}
    # Second city redirecting to the already-stopped CDN does not hit cdn.example again.
    assert f2.get(b) is None
    assert c2.calls == [a, cdn, b]


def test_default_run_reads_every_platform_not_just_five(monkeypatch) -> None:
    """#3180: with no --platform, no platform filter is applied, so CivicWeb, eScribe, IQM2 ... agendas are read too."""
    seen: dict = {}

    def fake_run(**kw):
        seen.update(kw)
        return 0, 0

    monkeypatch.setattr(doctext, "run", fake_run)
    monkeypatch.setattr(doctext, "_resolve_dsn", lambda: "postgresql://local/test")
    doctext.main([])
    assert tuple(seen["platforms"]) == ()
    sql = doctext.build_select_sql(with_platforms=False)
    assert "m.platform = ANY" not in sql
    for p in ("civicweb", "escribe", "iqm2", "primegov", "novusagenda", "municode_meetings", "cablecast"):
        assert p in doctext.PLATFORMS


def test_upcoming_documents_are_read_again_once_a_day_past_ones_are_not() -> None:
    """#2026: an agenda for a meeting today or later is re-read when its last read is REREAD_HOURS old; past meetings
    keep the skip-if-done rule."""
    sql = doctext.build_select_sql()
    assert "k.meeting_date >= current_date" in sql
    assert "t.extracted_at < now() - make_interval(hours => %(reread_hours)s)" in sql
    assert 12 <= doctext.REREAD_HOURS < 24


def test_select_docs_passes_the_reread_window() -> None:
    class Cur:
        def execute(self, sql, params):
            self.params = params

        def fetchall(self):
            return []

    cur = Cur()
    doctext.select_docs(cur, platforms=[], doc_types=["agenda"], skip_done=True)
    assert cur.params["reread_hours"] == doctext.REREAD_HOURS


def test_source_stamp_keeps_what_the_server_said() -> None:
    r = _Resp(200, b"%PDF-1.4 body", "application/pdf", headers={"etag": '"abc"', "last-modified": "Tue, 08 Dec 2026 10:00:00 GMT", "content-length": "2048"})
    assert doctext.source_stamp(r) == doctext.SourceStamp('"abc"', "Tue, 08 Dec 2026 10:00:00 GMT", 2048)
    bare = _Resp(200, b"0123456789", "application/pdf")
    assert doctext.source_stamp(bare) == doctext.SourceStamp(None, None, 10)


def test_upsert_records_the_source_stamp_and_refreshes_the_read_time() -> None:
    up = doctext._UPSERT_WITH_SOURCE
    for col in ("source_etag", "source_last_modified", "source_length"):
        assert col in up and f"ELSE EXCLUDED.{col} END" in " ".join(up.split())
    assert "extracted_at         = now()" in up
    assert "ADD COLUMN IF NOT EXISTS source_etag text" in doctext._SOURCE_DDL


def test_a_failed_reread_keeps_the_text_already_read() -> None:
    """#2026 review: an error or unreadable re-read of an upcoming agenda must not wipe its stored text."""
    up = " ".join(doctext._UPSERT_WITH_SOURCE.split())
    keep = "EXCLUDED.content IS NULL AND bronze.bronze_meeting_document_text.content IS NOT NULL"
    for col in ("content", "content_length", "word_count", "page_count", "extraction_method", "source_etag"):
        assert f"{col} = CASE WHEN {keep} THEN bronze.bronze_meeting_document_text.{col} ELSE EXCLUDED.{col} END" in up


def test_upsert_placeholders_match_its_columns() -> None:
    up = doctext._UPSERT_WITH_SOURCE
    cols = up.split("(", 1)[1].split(")", 1)[0]
    assert len([c for c in cols.split(",") if c.strip()]) == up.split("VALUES", 1)[1].split(")", 1)[0].count("%s") == 15


def test_upcoming_flag_reads_only_agendas_of_meetings_today_or_later(monkeypatch) -> None:
    """#3180: --upcoming selects what "Coming up" reads; the default run keeps every dated document."""
    assert "AND k.meeting_date >= current_date" in doctext.build_select_sql(upcoming_only=True)
    assert "AND k.meeting_date >= current_date\n" not in doctext.build_select_sql()
    seen: dict = {}

    def fake_run(**kw):
        seen.update(kw)
        return 0, 0

    monkeypatch.setattr(doctext, "run", fake_run)
    monkeypatch.setattr(doctext, "_resolve_dsn", lambda: "postgresql://local/test")
    doctext.main(["--upcoming"])
    assert seen["upcoming_only"] is True and tuple(seen["doc_types"]) == ("agenda",)


# --- #3183: conditional GET on a re-read -------------------------------------------------------------------------


class _HeaderClient(_FakeClient):
    """Records the request headers of every hop."""

    def __init__(self, responses: dict[str, _Resp]) -> None:
        super().__init__(responses)
        self.headers: list[dict[str, str] | None] = []

    def get(self, url: str, headers: dict[str, str] | None = None) -> _Resp:  # type: ignore[override]
        self.headers.append(headers)
        return super().get(url)


def _doc(url: str, etag: str | None = None, modified: str | None = None) -> doctext.PortalDoc:
    import datetime

    return doctext.PortalDoc(
        "legistar", "j_1", "1", "AL", url, doctext.url_sha256(url), "agenda", datetime.date(2026, 12, 20),
        etag, modified,
    )


def test_a_reread_sends_the_stored_stamp_and_a_304_keeps_the_text() -> None:
    url = "https://city.legistar.com/View.ashx?M=A&ID=1"
    client = _HeaderClient({url: _Resp(304)})
    f = doctext.PoliteFetcher(client, min_interval=0, sleep=lambda s: None)
    doc = _doc(url, '"v1"', "Tue, 08 Dec 2026 10:00:00 GMT")
    assert doctext.process(doc, f) == doctext.UNCHANGED
    assert client.headers == [{"If-None-Match": '"v1"', "If-Modified-Since": "Tue, 08 Dec 2026 10:00:00 GMT"}]


def test_only_the_stamp_the_server_gave_is_sent_and_a_new_document_is_unconditional() -> None:
    assert _doc("https://a.example/x", etag='"e"').conditional_headers() == {"If-None-Match": '"e"'}
    assert _doc("https://a.example/x", modified="Mon, 07 Dec 2026 09:00:00 GMT").conditional_headers() == {
        "If-Modified-Since": "Mon, 07 Dec 2026 09:00:00 GMT"
    }
    url = "https://a.example/new.pdf"
    client = _HeaderClient({url: _Resp(200, b"%PDF-1.4", headers={"etag": '"n"'})})
    f = doctext.PoliteFetcher(client, min_interval=0, sleep=lambda s: None)
    f.get(url, headers=_doc(url).conditional_headers() or None)
    assert client.headers == [None]


def test_a_changed_document_is_read_in_full() -> None:
    url = "https://a.example/agenda.html"
    html = ("<html><body><p>" + "Amended agenda item. " * 25 + "</p></body></html>").encode()
    client = _HeaderClient({url: _Resp(200, html, "text/html", headers={"etag": '"v2"'})})
    f = doctext.PoliteFetcher(client, min_interval=0, sleep=lambda s: None)
    text, _pages, method, stamp = doctext.process(_doc(url, '"v1"'), f)
    assert method == "html_text" and "Amended agenda item." in text and stamp.etag == '"v2"'
    assert client.headers == [{"If-None-Match": '"v1"'}]


def test_the_conditional_headers_go_through_a_redirect_hop_and_a_304_there_is_unchanged() -> None:
    origin = "https://manassascity.granicus.com/AgendaViewer.php?view_id=1&clip_id=2230"
    bad_s3 = "https://granicus_production_attachments.s3.amazonaws.com/manassascity/8b5b.pdf"
    good_s3 = "https://s3.amazonaws.com/granicus_production_attachments/manassascity/8b5b.pdf"
    client = _HeaderClient({origin: _Resp(302, headers={"location": bad_s3}), good_s3: _Resp(304)})
    f = doctext.PoliteFetcher(client, min_interval=0, sleep=lambda s: None)
    assert doctext.process(_doc(origin, '"s3etag"'), f) == doctext.UNCHANGED
    assert client.calls == [origin, good_s3]
    assert client.headers == [{"If-None-Match": '"s3etag"'}] * 2


def test_the_reread_query_selects_the_stored_stamp_and_a_304_moves_only_the_read_time() -> None:
    sql = doctext.build_select_sql(with_source=True)
    assert "s.source_etag, s.source_last_modified" in sql
    assert "LEFT JOIN bronze.bronze_meeting_document_text s ON" in sql
    assert "source_etag" not in doctext.build_select_sql()  # a dry run on an old table never names the new columns
    touch = " ".join(doctext._TOUCH_UNCHANGED.split())
    assert touch.startswith("UPDATE bronze.bronze_meeting_document_text SET extracted_at = now() WHERE")
    assert "content" not in touch and "source_" not in touch


def test_run_counts_a_304_as_unchanged_and_writes_no_text(monkeypatch) -> None:
    url = "https://city.legistar.com/View.ashx?M=A&ID=9"
    row = ("legistar", "j_1", "1", "AL", url, doctext.url_sha256(url), "agenda",
           __import__("datetime").date(2026, 12, 20), '"v1"', None)
    executed: list[tuple[str, tuple]] = []

    class Cur:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, sql, params=None):
            executed.append((sql, params))

        def fetchall(self):
            return [row]

        def fetchone(self):
            return (3,)

    class Conn(Cur):
        def cursor(self):
            return Cur()

        def close(self):
            pass

    import psycopg2

    monkeypatch.setattr(psycopg2, "connect", lambda dsn: Conn())

    class Client(_HeaderClient):
        def __init__(self, **kw):
            super().__init__({url: _Resp(304)})

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(doctext.httpx, "Client", Client)
    assert doctext.run(dsn="x", platforms=(), min_interval=0) == (0, 0)
    writes = [(sql, p) for sql, p in executed if isinstance(p, tuple) and not sql.startswith("SELECT")]
    assert len(writes) == 1 and writes[0][0] == doctext._TOUCH_UNCHANGED
    assert writes[0][1] == ("j_1", doctext.url_sha256(url))
    assert not any(sql == doctext._UPSERT_WITH_SOURCE for sql, _ in executed)


def _file(host: str, n: int, platform: str = "granicus") -> doctext.PortalDoc:
    url = f"https://{host}/{n}"
    return doctext.PortalDoc(platform, "j_1", "1", "AL", url, doctext.url_sha256(url), "agenda", date(2026, 12, 20 - n))


class _SlowClient:
    """Answers by host, and records how many requests ran at once, in all and per host."""

    def __init__(self, status: dict[str, int] | None = None) -> None:
        self.status = status or {}
        self.lock = threading.Lock()
        self.now: Counter[str] = Counter()
        self.most: Counter[str] = Counter()
        self.calls: list[str] = []

    def get(self, url: str) -> _Resp:
        host = doctext.host_of(url)
        with self.lock:
            self.calls.append(url)
            for key in ("all", host):
                self.now[key] += 1
                self.most[key] = max(self.most[key], self.now[key])
        time.sleep(0.02)
        with self.lock:
            self.now.subtract(("all", host))
        return _Resp(self.status.get(host, 200), b"<html><body>" + b"word " * 60 + b"</body></html>", "text/html")


def _read(docs, client, concurrency):
    stopped: dict[str, int] = {}
    got = list(doctext.read_sites(docs, client, concurrency=concurrency, min_interval=0, stopped_hosts=stopped))
    return got, stopped


def test_several_sites_are_read_at_once_and_each_one_file_at_a_time() -> None:
    docs = [_file(f"s{h}.gov", n) for n in range(4) for h in range(6)]
    client = _SlowClient()
    got, stopped = _read(docs, client, 3)
    assert len(got) == 24 and not stopped
    assert 1 < client.most["all"] <= 3
    assert all(client.most[f"s{h}.gov"] == 1 for h in range(6))
    # a site's files are read in the order given, newest first
    assert [d.url for d, _ in got if d.url.startswith("https://s0.gov/")] == [f"https://s0.gov/{n}" for n in range(4)]


def test_a_site_that_refuses_is_left_alone_and_the_others_go_on() -> None:
    docs = [_file(h, n) for h in ("no.gov", "yes.gov") for n in range(3)]
    client = _SlowClient({"no.gov": 403})
    got, stopped = _read(docs, client, 2)
    assert stopped == {"no.gov": 403}
    assert client.calls.count("https://no.gov/0") == 1 and "https://no.gov/1" not in client.calls
    assert len(got) == 3


def test_civicplus_sites_have_their_own_limit_and_refusals_in_a_row_stop_the_rest() -> None:
    cp = "civicplus_agenda_center"
    client = _SlowClient()
    _read([_file(f"c{h}.gov", 0, cp) for h in range(12)], client, 12)
    assert client.most["all"] <= doctext.SITES_AT_ONCE[cp]
    refusing = _SlowClient({f"c{h}.gov": 429 for h in range(40)})
    _read([_file(f"c{h}.gov", 0, cp) for h in range(40)], refusing, 12)
    assert len(refusing.calls) < doctext.REFUSALS_IN_A_ROW + doctext.SITES_AT_ONCE[cp]


def test_civicplus_sites_that_answer_nothing_count_as_refusals() -> None:
    cp = "civicplus_agenda_center"
    silent = _SlowClient({f"c{h}.gov": 500 for h in range(40)})
    got, stopped = _read([_file(f"c{h}.gov", 0, cp) for h in range(40)], silent, 12)
    assert len(got) < doctext.REFUSALS_IN_A_ROW + doctext.SITES_AT_ONCE[cp] and not stopped


def test_a_site_whose_files_keep_failing_is_left_for_the_next_run() -> None:
    client = _SlowClient({"down.gov": 500})
    got, stopped = _read([_file("down.gov", n) for n in range(15)], client, 1)
    assert len(got) == doctext.FAILURES_IN_A_ROW and not stopped


def test_stopping_early_stops_the_workers() -> None:
    client = _SlowClient()
    results = doctext.read_sites([_file(f"s{h}.gov", n) for h in range(4) for n in range(15)], client,
                                 concurrency=2, min_interval=0, stopped_hosts={})
    next(results)
    results.close()
    asked = len(client.calls)
    time.sleep(0.1)
    assert len(client.calls) == asked < 60


def test_days_keeps_recent_meetings_newest_first() -> None:
    sql = doctext.build_select_sql(recent=True)
    assert "k.meeting_date BETWEEN current_date - %(days)s AND current_date + %(ahead)s" in sql
    assert sql.rstrip().endswith("ORDER BY k.meeting_date DESC, k.platform")
    assert "%(days)s" not in doctext.build_select_sql()


class _CutOff:
    """A site that drops the VPN: every request over it fails, or is refused."""

    def __init__(self, status: int | None = None) -> None:
        self.status = status
        self.calls: list[str] = []

    def get(self, url: str) -> _Resp:
        self.calls.append(url)
        if self.status:
            return _Resp(self.status)
        raise httpx.ConnectError("[SSL: UNEXPECTED_EOF_WHILE_READING]")


def _home(monkeypatch, vpn: _CutOff, home_status: int = 200) -> tuple[doctext.PoliteFetcher, list[str], set[str]]:
    known: set[str] = set()
    asked: list[str] = []
    monkeypatch.setattr(doctext, "prefers_direct", lambda url: doctext.host_of(url) in known)
    monkeypatch.setattr(doctext, "remember_direct_host", lambda url: known.add(doctext.host_of(url)))

    def home(client, url, **kw):
        asked.append(url)
        return _Resp(home_status)

    return doctext.PoliteFetcher(vpn, min_interval=0, sleep=lambda s: None, home_line=home), asked, known


@pytest.mark.parametrize("vpn_status", [None, 403])
def test_a_site_that_drops_or_refuses_the_vpn_is_read_from_the_home_line_and_first_from_then_on(monkeypatch, vpn_status) -> None:
    vpn = _CutOff(vpn_status)
    f, asked, known = _home(monkeypatch, vpn)
    assert f.get("https://city.gov/1").status_code == 200
    assert f.get("https://city.gov/2").status_code == 200
    assert vpn.calls == ["https://city.gov/1"]  # the second file doesn't wait 12 seconds for the VPN
    assert asked == ["https://city.gov/1", "https://city.gov/2"] and known == {"city.gov"}


def test_a_403_from_the_home_line_too_stops_the_site_and_a_429_is_never_retried(monkeypatch) -> None:
    f, asked, known = _home(monkeypatch, _CutOff(403), home_status=403)
    assert f.get("https://city.gov/1") is None
    assert f.stopped_hosts == {"city.gov": 403} and len(asked) == 1 and not known
    f, asked, _ = _home(monkeypatch, _CutOff(429))
    assert f.get("https://city.gov/1") is None and asked == []


def test_one_governments_files_can_be_read_alone() -> None:
    assert "m.jurisdiction_id = ANY(%(places)s)" in doctext.build_select_sql(with_places=True)
    assert "%(places)s" not in doctext.build_select_sql()


PRIMEGOV = [f"t{h}.primegov.com" for h in range(5)]


def test_primegov_portals_are_read_one_at_a_time_with_the_pause_between_them_too(monkeypatch) -> None:
    monkeypatch.setattr(doctext, "vendor_interval", lambda host: 0.05 if host in PRIMEGOV else 0.0)
    started: list[float] = []

    class Client(_SlowClient):
        def get(self, url: str) -> _Resp:
            started.append(time.monotonic())
            return super().get(url)

    client = Client()
    got, _ = _read([_file(h, n, "primegov") for h in PRIMEGOV for n in range(2)], client, 12)
    assert len(got) == 10 and client.most["all"] == 1
    assert min(b - a for a, b in itertools.pairwise(started)) >= 0.045  # another portal is the same vendor


def test_one_refusal_ends_primegov_for_the_run_and_nothing_else(monkeypatch) -> None:
    monkeypatch.setattr(doctext, "vendor_interval", lambda host: 0.0)
    client = _SlowClient({PRIMEGOV[1]: 429})
    got, stopped = _read([_file(h, 0, "primegov") for h in PRIMEGOV] + [_file(f"s{n}.gov", 0) for n in range(6)], client, 3)
    assert stopped == {PRIMEGOV[1]: 429}
    assert [u for u in client.calls if "primegov" in u] == [f"https://{h}/0" for h in PRIMEGOV[:2]]
    assert len(got) == 1 + 6


def test_a_refusal_is_told_at_once_while_another_site_is_still_answering() -> None:
    slow = threading.Event()
    told: dict[str, int] = {}
    heard = threading.Event()

    class Client(_SlowClient):
        def get(self, url: str) -> _Resp:
            if httpx.URL(url).host == "slow.gov":
                slow.wait(5)
            return super().get(url)

    def on_refused(host: str, why: int) -> None:
        told[host] = why
        heard.set()

    results = doctext.read_sites([_file("slow.gov", 0), _file("no.gov", 0)], Client({"no.gov": 429}), concurrency=2,
                                 min_interval=0, stopped_hosts={}, on_refused=on_refused)
    reader = threading.Thread(target=lambda: list(results))
    reader.start()
    try:
        assert heard.wait(3) and told == {"no.gov": 429} and reader.is_alive()
    finally:
        slow.set()
        reader.join()
