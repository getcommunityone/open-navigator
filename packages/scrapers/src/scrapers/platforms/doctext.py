"""
Read the agenda and minutes documents that meeting portals link to (#2010).

``bronze.bronze_platform_meeting`` keeps the ``agenda_url`` / ``minutes_url`` links
of Legistar, Granicus, CivicPlus Agenda Center and Swagit meetings, but not the
documents' text. This module downloads each linked document and upserts the text
into ``bronze.bronze_meeting_document_text`` (the table, DDL and upsert are owned
by :mod:`scrapers.suiteone.doctext`), keyed ``(jurisdiction_id, url_sha256)`` with
``url_sha256`` computed exactly as ``stg_platform_meeting_documents`` does, so
``event_meeting_document`` joins the text back on.

Content is sniffed, never assumed:

- a PDF is read with PyMuPDF (``pymupdf_text``); one with no embedded text is
  recorded ``empty_needs_ocr`` for a later OCR pass;
- an HTML page (a portal's agenda viewer) has its visible text read
  (``html_text``);
- anything else is recorded ``not_pdf``; a failed download is ``error`` and is
  retried on the next run. Nothing is invented.

Politeness (AGENTS.md "Scraping"): identifies as ``open-navigator``, waits
``--min-interval`` seconds between requests to one host, and stops requesting a
host for the rest of the run after an HTTP 403 or 429 from it.

Usage:
    python -m scrapers.platforms.doctext --dry-run
    python -m scrapers.platforms.doctext --platform legistar --limit 200
    python -m scrapers.platforms.doctext --platform granicus --min-interval 2

Already-extracted documents are skipped, so the command resumes where it stopped.
An upcoming meeting's agenda is read again once a day (#2026) as a conditional GET: the stored ETag and
Last-Modified go back as ``If-None-Match`` / ``If-Modified-Since``, and a ``304 Not Modified`` keeps the stored text
and moves only ``extracted_at`` (#3183).
Text lands in ``event_meeting_document.content``, which is mirrored to Neon.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any, Protocol
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx
from loguru import logger

from scrapers.net.direct import get_with_direct_fallback
from scrapers.platforms.http import vendor_interval
from scrapers.suiteone.doctext import _DDL, _TEXT_TABLE, _UA, extract_pdf_text
from scrapers.suiteone.scrape import _resolve_dsn

# #3180: every platform whose meetings land in bronze_platform_meeting with document links. The default run reads them
# all; it used to read only the first five, so CivicWeb, eScribe, IQM2, PrimeGov, NovusAGENDA, Municode Meetings and
# Cablecast agendas were linked but never read. The document is fetched and sniffed the same way whatever the platform.
PLATFORMS: tuple[str, ...] = (
    "legistar", "granicus", "civicplus_agenda_center", "swagit", "civicclerk",
    "civicweb", "escribe", "iqm2", "primegov", "novusagenda", "municode_meetings", "cablecast",
    "powerdms", "boardbook", "eboard", "parentsquare", "own_website",
)
DOC_TYPES: tuple[str, ...] = ("agenda", "minutes")
BLOCK_STATUSES: frozenset[int] = frozenset({403, 429})
REDIRECT_STATUSES: frozenset[int] = frozenset({301, 302, 303, 307, 308})
MAX_REDIRECTS = 10
# Virtual-hosted S3 bucket whose name contains an underscore (e.g. Granicus's
# granicus_production_attachments.s3.amazonaws.com). Python's TLS hostname check rejects
# underscores against *.s3.amazonaws.com; path-style fetches the same object under a valid cert (#2022).
_S3_HOST_RE = re.compile(r"^(?P<bucket>[^.]+)\.(?P<endpoint>s3(?:[.-][a-z]{2}-[a-z-]+-\d+)?\.amazonaws\.com)$")
# Below this many characters a rendered HTML page is a shell (script/menu), not a document.
MIN_HTML_CHARS = 200

# The key expression of dbt_project/models/staging/stg_platform_meeting_documents.sql.
# Keep identical: encode(sha256(convert_to(document_url, 'UTF8')), 'hex').
URL_SHA256_SQL = "encode(sha256(convert_to(d.document_url, 'UTF8')), 'hex')"


def url_sha256(url: str) -> str:
    """Python twin of :data:`URL_SHA256_SQL` (hex SHA-256 of the UTF-8 URL)."""
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


def build_select_sql(
    *, skip_done: bool = True, with_platforms: bool = False, upcoming_only: bool = False, with_source: bool = False
) -> str:
    """Documents of dated, jurisdiction-tagged platform meetings that still need text.

    Mirrors the staging model's rows (a document URL on a meeting with a
    ``jurisdiction_id`` and a ``meeting_date``; URLs are trimmed as staging does).
    ``bronze_meeting_document_text`` also requires a geoid and a state, so meetings
    without them are left out. A document already in the text table is skipped
    unless its last attempt was an ``error``, which is retried.

    #2026: an agenda is posted days before its meeting and often amended at the same URL, so a document of a meeting
    dated today or later is read again once its last read is ``%(reread_hours)s`` hours old. Past meetings keep the
    skip-if-done rule.

    #3183: ``with_source`` also selects the ``source_etag`` and ``source_last_modified`` stored at the last read, so a
    re-read can ask the server whether the document changed (it needs the table and its #2026 columns to exist).
    """
    done = (
        f"""
      AND NOT EXISTS (
          SELECT 1 FROM {_TEXT_TABLE} t
          WHERE t.jurisdiction_id = k.jurisdiction_id
            AND t.url_sha256 = k.url_sha256
            AND t.extraction_method <> 'error'
            AND NOT (k.meeting_date >= current_date
                     AND t.extracted_at < now() - make_interval(hours => %(reread_hours)s))
      )"""
        if skip_done
        else ""
    )
    platforms = "AND m.platform = ANY(%(platforms)s)" if with_platforms else ""
    # #3180: "Coming up" needs only the agendas of meetings today or later; a full catch-up of past minutes can wait.
    upcoming = "AND k.meeting_date >= current_date" if upcoming_only else ""
    source_cols = ",\n       s.source_etag, s.source_last_modified" if with_source else ""
    source_join = (
        f"\nLEFT JOIN {_TEXT_TABLE} s ON s.jurisdiction_id = k.jurisdiction_id AND s.url_sha256 = k.url_sha256"
        if with_source
        else ""
    )
    return f"""
WITH k AS (
    SELECT DISTINCT ON (m.jurisdiction_id, {URL_SHA256_SQL})
           m.platform,
           m.jurisdiction_id,
           substring(m.jurisdiction_id from '_(\\d+)$')        AS census_geoid,
           m.state_code,
           d.document_url                                     AS url,
           {URL_SHA256_SQL}                                   AS url_sha256,
           d.doc_type,
           m.meeting_date
    FROM bronze.bronze_platform_meeting m
    CROSS JOIN LATERAL (
        VALUES ('agenda'::text,  nullif(btrim(m.agenda_url), '')),
               ('minutes'::text, nullif(btrim(m.minutes_url), ''))
    ) AS d(doc_type, document_url)
    WHERE d.document_url IS NOT NULL
      AND nullif(btrim(m.jurisdiction_id), '') IS NOT NULL
      AND m.meeting_date IS NOT NULL
      AND nullif(btrim(m.state_code), '') IS NOT NULL
      AND d.doc_type = ANY(%(doc_types)s)
      {platforms}
    ORDER BY m.jurisdiction_id, {URL_SHA256_SQL}, m.meeting_date DESC
)
SELECT k.platform, k.jurisdiction_id, k.census_geoid, k.state_code, k.url, k.url_sha256,
       k.doc_type, k.meeting_date{source_cols}
FROM k{source_join}
WHERE k.census_geoid IS NOT NULL
  {upcoming}
  {done}
ORDER BY k.platform, k.meeting_date DESC
"""


@dataclass(frozen=True)
class PortalDoc:
    platform: str
    jurisdiction_id: str
    census_geoid: str
    state_code: str
    url: str
    url_sha256: str
    doc_type: str
    meeting_date: date
    #: what the server said at the last read (#2026), sent back on a re-read as a conditional GET (#3183)
    source_etag: str | None = None
    source_last_modified: str | None = None

    def conditional_headers(self) -> dict[str, str]:
        """``If-None-Match`` / ``If-Modified-Since`` from the stored stamp; empty for a document never read."""
        headers: dict[str, str] = {}
        if self.source_etag:
            headers["If-None-Match"] = self.source_etag
        if self.source_last_modified:
            headers["If-Modified-Since"] = self.source_last_modified
        return headers


def host_of(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


def rewrite_s3_underscore_url(url: str) -> str:
    """Rewrite virtual-hosted S3 URLs whose bucket has an underscore to path-style (#2022).

    ``https://granicus_production_attachments.s3.amazonaws.com/client/file.pdf`` fails Python's
    TLS hostname check against ``*.s3.amazonaws.com``; ``https://s3.amazonaws.com/<bucket>/<key>``
    fetches the same object with a certificate that matches. All other URLs are returned unchanged.
    """
    parts = urlsplit(url)
    if parts.scheme.lower() not in ("http", "https"):
        return url
    host = (parts.hostname or "").lower()
    m = _S3_HOST_RE.match(host)
    if not m or "_" not in m.group("bucket"):
        return url
    bucket = m.group("bucket")
    endpoint = m.group("endpoint")
    netloc = f"{endpoint}:{parts.port}" if parts.port else endpoint
    path = parts.path if parts.path.startswith("/") else f"/{parts.path}"
    return urlunsplit((parts.scheme, netloc, f"/{bucket}{path}", parts.query, parts.fragment))


class _Getter(Protocol):
    def get(self, url: str, **kw: Any) -> Any: ...


#: 304 Not Modified: the document is unchanged since the stamp sent in a conditional GET (#3183).
NOT_MODIFIED = 304


class PoliteFetcher:
    """One request at a time, ``min_interval`` apart per host, host dropped on 403/429."""

    def __init__(
        self,
        client: _Getter,
        *,
        min_interval: float = 1.0,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.client = client
        self.min_interval = min_interval
        self._sleep = sleep
        self._clock = clock
        self._last: dict[str, float] = {}
        self.stopped_hosts: dict[str, int] = {}

    def is_stopped(self, url: str) -> bool:
        return host_of(url) in self.stopped_hosts

    def get(self, url: str, headers: dict[str, str] | None = None) -> Any | None:
        """The response, or None when the host is stopped (no request is made).

        ``headers`` are sent on every hop (#3183: ``If-None-Match`` / ``If-Modified-Since``); a ``304 Not Modified``
        is returned as is, not raised.

        Follows redirects manually (expecting a client with ``follow_redirects=False``) so
        underscore-bucket S3 redirects can be rewritten to path-style before the TLS handshake
        (#2022). A 403/429 stops the host for the rest of the run and returns None.
        Other HTTP errors raise (the caller records ``error``).
        """
        host = host_of(url)
        if host in self.stopped_hosts:
            return None
        wait = self._last.get(host, float("-inf")) + max(self.min_interval, vendor_interval(host)) - self._clock()
        if wait > 0:
            self._sleep(wait)
        self._last[host] = self._clock()
        current = rewrite_s3_underscore_url(url)
        for _ in range(MAX_REDIRECTS + 1):
            hop_host = host_of(current)
            if hop_host in self.stopped_hosts:
                return None
            resp = (
                get_with_direct_fallback(self.client, current, headers=headers)
                if headers
                else get_with_direct_fallback(self.client, current)
            )
            if resp.status_code in REDIRECT_STATUSES:
                location = resp.headers.get("location")
                if not location:
                    return resp
                current = rewrite_s3_underscore_url(urljoin(current, location))
                continue
            if resp.status_code in BLOCK_STATUSES:
                self.stopped_hosts[hop_host] = resp.status_code
                logger.warning("HTTP {} from {}: no more requests to this host in this run", resp.status_code, hop_host)
                return None
            if resp.status_code == NOT_MODIFIED:
                return resp
            resp.raise_for_status()
            return resp
        raise httpx.TooManyRedirects(f"Exceeded {MAX_REDIRECTS} redirects for {url}")


def html_visible_text(markup: bytes | str) -> str:
    """Visible text of an HTML page (scripts, styles and navigation chrome dropped)."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(markup, "html.parser")
    for tag in soup(["script", "style", "noscript", "template", "head"]):
        tag.decompose()
    lines = (ln.strip() for ln in soup.get_text("\n").splitlines())
    return "\n".join(ln for ln in lines if ln).replace("\x00", "").strip()


def read_document(resp: Any) -> tuple[str, int | None, str]:
    """(text, page_count, extraction_method) for a fetched response; sniffs the content."""
    body: bytes = resp.content
    ctype = resp.headers.get("content-type", "").lower()
    if body[:5].startswith(b"%PDF") or "pdf" in ctype:
        text, pages = extract_pdf_text(body)
        return text, pages, ("pymupdf_text" if text else "empty_needs_ocr")
    head = body[:2048].lstrip().lower()
    if "html" in ctype or head.startswith((b"<!doctype html", b"<html")):
        text = html_visible_text(body)
        if len(text) >= MIN_HTML_CHARS:
            return text, None, "html_text"
        return "", None, "not_pdf"
    return "", None, "not_pdf"


@dataclass(frozen=True)
class SourceStamp:
    """#2026: what the server said about the document when it was read, kept to see when an agenda changed."""

    etag: str | None = None
    last_modified: str | None = None
    length: int | None = None


def source_stamp(resp: Any) -> SourceStamp:
    """The response's ETag, Last-Modified and size (Content-Length, else the body read)."""
    headers = getattr(resp, "headers", {}) or {}
    raw_len = headers.get("content-length")
    try:
        length: int | None = int(raw_len) if raw_len is not None else len(resp.content)
    except (TypeError, ValueError):
        length = None
    return SourceStamp(etag=headers.get("etag"), last_modified=headers.get("last-modified"), length=length)


#: :func:`process` result for a document the server says is unchanged (304): keep its text and stamp (#3183).
UNCHANGED = "unchanged"


def process(doc: PortalDoc, fetcher: PoliteFetcher) -> tuple[str, int | None, str, SourceStamp] | str | None:
    """Read one document. None means the host is stopped: write nothing, retry next run.

    A document with a stored stamp is asked for conditionally; :data:`UNCHANGED` means the server answered 304, so
    the stored text stays and only the read time moves (#3183)."""
    try:
        resp = fetcher.get(doc.url, headers=doc.conditional_headers() or None)
        if resp is None:
            return None
        if resp.status_code == NOT_MODIFIED:
            return UNCHANGED
        return (*read_document(resp), source_stamp(resp))
    except Exception as exc:  # noqa: BLE001 — one bad document must not abort the run
        logger.warning("Read failed {} {}: {}", doc.jurisdiction_id, doc.url, exc)
        return "", None, "error", SourceStamp()


def _table_exists(cur: Any) -> bool:
    cur.execute("SELECT to_regclass(%s) IS NOT NULL", (_TEXT_TABLE,))
    return bool(cur.fetchone()[0])


# #2026: columns that record what the server said at the last read (nullable; older rows have none).
_SOURCE_DDL = f"""
ALTER TABLE {_TEXT_TABLE}
    ADD COLUMN IF NOT EXISTS source_etag text,
    ADD COLUMN IF NOT EXISTS source_last_modified text,
    ADD COLUMN IF NOT EXISTS source_length bigint;
"""

# #2026 review: a re-read that fails (an error, or no readable text) never replaces text already read; the row keeps
# its last good read and only the read time moves on, so tomorrow's run tries again.
_KEEP_OLD = (
    f"EXCLUDED.content IS NULL AND {_TEXT_TABLE}.content IS NOT NULL"
)

_UPSERT_WITH_SOURCE = f"""
INSERT INTO {_TEXT_TABLE} (
    jurisdiction_id, census_geoid, state_code, url, url_sha256, doc_type,
    meeting_date, content, content_length, word_count, page_count, extraction_method,
    source_etag, source_last_modified, source_length
) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
ON CONFLICT (jurisdiction_id, url_sha256) DO UPDATE SET
    meeting_date         = EXCLUDED.meeting_date,
    content              = CASE WHEN {_KEEP_OLD} THEN {_TEXT_TABLE}.content ELSE EXCLUDED.content END,
    content_length       = CASE WHEN {_KEEP_OLD} THEN {_TEXT_TABLE}.content_length ELSE EXCLUDED.content_length END,
    word_count           = CASE WHEN {_KEEP_OLD} THEN {_TEXT_TABLE}.word_count ELSE EXCLUDED.word_count END,
    page_count           = CASE WHEN {_KEEP_OLD} THEN {_TEXT_TABLE}.page_count ELSE EXCLUDED.page_count END,
    extraction_method    = CASE WHEN {_KEEP_OLD} THEN {_TEXT_TABLE}.extraction_method ELSE EXCLUDED.extraction_method END,
    source_etag          = CASE WHEN {_KEEP_OLD} THEN {_TEXT_TABLE}.source_etag ELSE EXCLUDED.source_etag END,
    source_last_modified = CASE WHEN {_KEEP_OLD} THEN {_TEXT_TABLE}.source_last_modified ELSE EXCLUDED.source_last_modified END,
    source_length        = CASE WHEN {_KEEP_OLD} THEN {_TEXT_TABLE}.source_length ELSE EXCLUDED.source_length END,
    extracted_at         = now()
"""

#: Hours after which an upcoming meeting's document is read again (#2026). Below a day, so a nightly run that starts a
#: little earlier than the night before still re-reads it.
REREAD_HOURS = 20

#: #3183: a 304 re-read moves only the read time; the text, method and stamp stay as they were.
_TOUCH_UNCHANGED = f"""
UPDATE {_TEXT_TABLE} SET extracted_at = now()
WHERE jurisdiction_id = %s AND url_sha256 = %s
"""


def select_docs(
    cur: Any,
    *,
    platforms: Sequence[str],
    doc_types: Sequence[str],
    skip_done: bool,
    reread_hours: int = REREAD_HOURS,
    upcoming_only: bool = False,
    with_source: bool = False,
) -> list[PortalDoc]:
    sql = build_select_sql(
        skip_done=skip_done, with_platforms=bool(platforms), upcoming_only=upcoming_only, with_source=with_source
    )
    cur.execute(sql, {"platforms": list(platforms), "doc_types": list(doc_types), "reread_hours": reread_hours})
    return [PortalDoc(*row) for row in cur.fetchall()]


def run(
    *,
    dsn: str,
    platforms: Sequence[str],
    doc_types: Sequence[str] = DOC_TYPES,
    limit: int | None = None,
    min_interval: float = 1.0,
    dry_run: bool = False,
    upcoming_only: bool = False,
) -> tuple[int, int]:
    """Extract portal documents. Returns (processed, with_text)."""
    import psycopg2

    conn = psycopg2.connect(dsn)
    processed = with_text = upcoming_read = unchanged = 0
    today = date.today()
    try:
        if dry_run:
            with conn.cursor() as cur:
                skip_done = _table_exists(cur)
                if not skip_done:
                    logger.warning("{} does not exist yet: every document counts as to-do", _TEXT_TABLE)
                docs = select_docs(cur, platforms=platforms, doc_types=doc_types, skip_done=skip_done, upcoming_only=upcoming_only)
        else:
            with conn, conn.cursor() as cur:
                cur.execute(_DDL)  # idempotent; recreates the table lost in the 2026-11-30 drop
                cur.execute(_SOURCE_DDL)
            with conn.cursor() as cur:
                docs = select_docs(
                    cur, platforms=platforms, doc_types=doc_types, skip_done=True, upcoming_only=upcoming_only,
                    with_source=True,
                )
        if limit:
            docs = docs[:limit]
        by_host = Counter((d.platform, host_of(d.url)) for d in docs)
        logger.info("Portal documents to read: {}", len(docs))
        for (platform, host), n in sorted(by_host.items()):
            logger.info("  {:<24} {:<45} {:>6}", platform, host, n)
        if dry_run:
            logger.success("Dry run: {} documents would be fetched; nothing downloaded or written.", len(docs))
            return 0, 0

        # follow_redirects=False so PoliteFetcher follows redirects hop-by-hop and can rewrite
        # underscore-bucket S3 redirects to path-style before Python's TLS check (#2022).
        with httpx.Client(follow_redirects=False, timeout=45.0, headers={"User-Agent": _UA}) as client:
            fetcher = PoliteFetcher(client, min_interval=min_interval)
            for doc in docs:
                result = process(doc, fetcher)
                if result is None:
                    continue
                if result == UNCHANGED:
                    unchanged += 1
                    with conn, conn.cursor() as cur:
                        cur.execute(_TOUCH_UNCHANGED, (doc.jurisdiction_id, doc.url_sha256))
                    continue
                text, pages, method, stamp = result
                processed += 1
                with_text += bool(text)
                upcoming_read += doc.meeting_date >= today
                with conn, conn.cursor() as cur:
                    cur.execute(_UPSERT_WITH_SOURCE, (
                        doc.jurisdiction_id, doc.census_geoid, doc.state_code, doc.url,
                        doc.url_sha256, doc.doc_type, doc.meeting_date, text or None,
                        len(text), len(text.split()), pages, method,
                        stamp.etag, stamp.last_modified, stamp.length,
                    ))
        logger.info("Documents of meetings today or later read this run (new or re-read, #2026): {}", upcoming_read)
        logger.info("Documents unchanged since their last read (304 Not Modified, kept as they were, #3183): {}", unchanged)
        if fetcher.stopped_hosts:
            logger.warning("Hosts stopped this run (rerun later): {}", fetcher.stopped_hosts)
        return processed, with_text
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Extract agenda/minutes text from meeting-portal links into bronze.")
    p.add_argument("--platform", action="append", choices=PLATFORMS,
                   help="limit to a platform (repeatable); default all of: " + ",".join(PLATFORMS))
    p.add_argument("--limit", type=int, default=None, help="cap documents this run")
    p.add_argument("--min-interval", type=float, default=1.0,
                   help="seconds between requests to one host (default 1.0)")
    p.add_argument("--dry-run", action="store_true",
                   help="count what would be fetched per platform/host; no downloads, no writes")
    p.add_argument("--dsn", default=None, help="Postgres DSN (default: the local warehouse)")
    p.add_argument("--upcoming", action="store_true",
                   help="only agendas of meetings today or later (what 'Coming up' reads, #3180)")
    args = p.parse_args(argv)

    processed, with_text = run(
        dsn=args.dsn or _resolve_dsn(),
        platforms=args.platform or (),  # no --platform: every platform (no filter), #3180
        limit=args.limit,
        min_interval=args.min_interval,
        dry_run=args.dry_run,
        doc_types=("agenda",) if args.upcoming else DOC_TYPES,
        upcoming_only=args.upcoming,
    )
    if not args.dry_run:
        logger.success(
            "Processed {} documents; text from {} ({:.0f}%). Scanned PDFs are 'empty_needs_ocr'.",
            processed, with_text, (100.0 * with_text / processed) if processed else 0.0,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
