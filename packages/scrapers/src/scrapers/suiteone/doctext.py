"""
Extract the full TEXT of scraped SuiteOne agenda/minutes PDFs into bronze, so
the documents become full-text searchable and can feed the meeting analysis as
context (the official record carries dollar amounts / vote tallies / staff
recommendations the spoken transcript often only alludes to).

Downloads each agenda/minutes PDF (URLs already in bronze), extracts digital
text with PyMuPDF, and upserts into ``bronze.bronze_meeting_document_text``
(this module owns the DDL, mirroring the scraped-meetings loader). Scanned PDFs
with no embedded text are recorded with method ``empty_needs_ocr`` for a later
OCR pass — we do NOT fabricate content.

Usage:
    python -m scrapers.suiteone.doctext --jurisdiction-id tuscaloosa_0177256 \
        [--doc-types agenda,minutes] [--limit N] [--sleep 0.25] [--dry-run]
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import time
from typing import Optional

import httpx
from loguru import logger

from scrapers.net.direct import get_with_direct_fallback
from scrapers.suiteone.portal import (
    PortalMovedError,
    PortalUnavailableError,
    ensure_same_host,
)
from scrapers.suiteone.scrape import _TABLE, _census_geoid, _resolve_dsn

_TEXT_TABLE = "bronze.bronze_meeting_document_text"
_UA = "Mozilla/5.0 (compatible; open-navigator/1.0; civic-data)"
# Stop a pass after this many downloads fail in a row: the portal is down or
# retired, and every remaining row would fail too (#394: 2,129 failed requests).
MAX_CONSECUTIVE_FAILURES = 5


def _check_breaker(failures: int, url: str, exc: Exception) -> None:
    if failures >= MAX_CONSECUTIVE_FAILURES:
        raise PortalUnavailableError(
            f"{failures} documents in a row failed to download (last {url}: {exc}). "
            "The portal looks down or retired."
        ) from exc

_DDL = f"""
CREATE TABLE IF NOT EXISTS {_TEXT_TABLE} (
    id              bigserial PRIMARY KEY,
    jurisdiction_id text        NOT NULL,
    census_geoid    text        NOT NULL,
    state_code      char(2)     NOT NULL,
    url             text        NOT NULL,
    url_sha256      char(64)    NOT NULL,
    doc_type        text        NOT NULL,
    meeting_date    date,
    content         text,
    content_length  integer,
    word_count      integer,
    page_count      integer,
    extraction_method text      NOT NULL,
    extracted_at    timestamptz NOT NULL DEFAULT now(),
    UNIQUE (jurisdiction_id, url_sha256)
);
"""

_SELECT = f"""
SELECT url, url_sha256, doc_type, meeting_date, census_geoid, state_code
FROM {_TABLE}
WHERE jurisdiction_id = %s
  AND meeting_date_source = 'suiteone_listing'
  AND resource_kind = 'pdf'
  AND doc_type = ANY(%s)
  AND url_sha256 NOT IN (SELECT url_sha256 FROM {_TEXT_TABLE} WHERE jurisdiction_id = %s)
ORDER BY meeting_date DESC NULLS LAST
"""

_UPSERT = f"""
INSERT INTO {_TEXT_TABLE} (
    jurisdiction_id, census_geoid, state_code, url, url_sha256, doc_type,
    meeting_date, content, content_length, word_count, page_count, extraction_method
) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
ON CONFLICT (jurisdiction_id, url_sha256) DO UPDATE SET
    content           = EXCLUDED.content,
    content_length    = EXCLUDED.content_length,
    word_count        = EXCLUDED.word_count,
    page_count        = EXCLUDED.page_count,
    extraction_method = EXCLUDED.extraction_method,
    extracted_at      = now()
"""


def extract_pdf_text(content: bytes) -> tuple[str, int]:
    """Return (text, page_count) from PDF bytes via PyMuPDF."""
    import fitz  # PyMuPDF — lazy import

    parts: list[str] = []
    with fitz.open(stream=content, filetype="pdf") as doc:
        page_count = doc.page_count
        for page in doc:
            parts.append(page.get_text("text"))
    # Postgres text columns reject NUL (0x00), which PDF extraction can emit.
    text = "\n".join(parts).replace("\x00", "").strip()
    return text, page_count


_OCR_ENGINE = None


def _get_ocr_engine():
    """Lazily build a single RapidOCR engine (expensive to init; reuse it)."""
    global _OCR_ENGINE
    if _OCR_ENGINE is None:
        from rapidocr_onnxruntime import RapidOCR  # lazy: only when --ocr is used

        _OCR_ENGINE = RapidOCR()
    return _OCR_ENGINE


def ocr_pdf_text(content: bytes, *, dpi: int = 200, max_pages: int = 30) -> tuple[str, int]:
    """OCR a scanned PDF: render pages with PyMuPDF (no poppler) and run RapidOCR
    (onnxruntime, no Tesseract). Returns (text, page_count). Caps pages to bound
    runtime; emits '' (never fabricated) when OCR finds nothing.
    """
    import fitz  # PyMuPDF
    import numpy as np

    engine = _get_ocr_engine()
    parts: list[str] = []
    with fitz.open(stream=content, filetype="pdf") as doc:
        page_count = doc.page_count
        for i in range(min(page_count, max_pages)):
            pix = doc[i].get_pixmap(dpi=dpi)
            img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
            if pix.n == 4:  # RGBA -> RGB (RapidOCR wants 3 channels)
                img = img[:, :, :3]
            result, _ = engine(img)
            if result:
                parts.append("\n".join(line[1] for line in result))
    text = "\n".join(parts).replace("\x00", "").strip()
    return text, page_count


# Re-OCR the rows a prior text pass left empty (scanned PDFs with no embedded text).
_OCR_SELECT = f"""
SELECT url, url_sha256, doc_type, meeting_date
FROM {_TEXT_TABLE}
WHERE jurisdiction_id = %s
  AND extraction_method IN ('empty_needs_ocr', 'error')
ORDER BY meeting_date DESC NULLS LAST
"""

_OCR_UPDATE = f"""
UPDATE {_TEXT_TABLE}
SET content = %s, content_length = %s, word_count = %s, page_count = %s,
    extraction_method = %s, extracted_at = now()
WHERE jurisdiction_id = %s AND url_sha256 = %s
"""


def extract(jurisdiction_id: str, *, doc_types: list[str], dsn: str,
            limit: Optional[int], sleep: float, dry_run: bool) -> tuple[int, int]:
    import psycopg2

    conn = psycopg2.connect(dsn)
    geoid = _census_geoid(jurisdiction_id)
    extracted = with_text = failures = 0
    try:
        # Idempotent schema — created even on a dry run so the resumability
        # NOT IN subquery has a table to reference (creates nothing else).
        with conn, conn.cursor() as cur:
            cur.execute(_DDL)
        with conn.cursor() as cur:
            cur.execute(_SELECT, (jurisdiction_id, doc_types, jurisdiction_id))
            rows = cur.fetchall()
        if limit:
            rows = rows[:limit]
        logger.info("Documents to extract for {} ({}): {}", jurisdiction_id, ",".join(doc_types), len(rows))

        with httpx.Client(follow_redirects=True, timeout=45.0, headers={"User-Agent": _UA}) as client:
            for url, url_sha, doc_type, meeting_date, dgeoid, state_code in rows:
                text, pages, method = "", None, "error"
                try:
                    resp = get_with_direct_fallback(client, url)
                    ensure_same_host(resp, url)
                    resp.raise_for_status()
                    if "pdf" not in resp.headers.get("content-type", "").lower() and not resp.content[:5].startswith(b"%PDF"):
                        method = "not_pdf"
                    else:
                        text, pages = extract_pdf_text(resp.content)
                        method = "pymupdf_text" if text else "empty_needs_ocr"
                except PortalMovedError:
                    # The whole portal is gone (#394): every other row would fail
                    # the same way. Stop now, write no 'error' row for it, and keep
                    # the text already extracted for older documents.
                    raise
                except Exception as exc:  # noqa: BLE001 — one bad PDF must not abort
                    logger.warning("Extract failed id-sha={} {}: {}", url_sha[:12], url, exc)
                    failures += 1
                    _check_breaker(failures, url, exc)
                else:
                    failures = 0

                if text:
                    with_text += 1
                extracted += 1
                if dry_run:
                    logger.info("  {:<7} {} pages={} chars={} ({})", doc_type, meeting_date, pages, len(text), method)
                else:
                    with conn, conn.cursor() as cur:
                        cur.execute(_UPSERT, (
                            jurisdiction_id, dgeoid or geoid, state_code, url,
                            hashlib.sha256(url.encode()).hexdigest() if not url_sha else url_sha,
                            doc_type, meeting_date, text or None,
                            len(text) if text else 0, len(text.split()) if text else 0, pages, method,
                        ))
                if sleep:
                    time.sleep(sleep)
        return extracted, with_text
    finally:
        conn.close()


def run_ocr(jurisdiction_id: str, *, dsn: str, limit: Optional[int], sleep: float,
            dpi: int, max_pages: int, dry_run: bool) -> tuple[int, int]:
    """Re-process the rows a prior pass left scanned/empty: download, OCR, update."""
    import psycopg2

    conn = psycopg2.connect(dsn)
    processed = recovered = failures = 0
    try:
        with conn.cursor() as cur:
            cur.execute(_OCR_SELECT, (jurisdiction_id,))
            rows = cur.fetchall()
        if limit:
            rows = rows[:limit]
        logger.info("Scanned/empty docs to OCR for {}: {}", jurisdiction_id, len(rows))

        with httpx.Client(follow_redirects=True, timeout=60.0, headers={"User-Agent": _UA}) as client:
            for url, url_sha, doc_type, meeting_date in rows:
                text, pages, method = "", None, "ocr_error"
                try:
                    resp = get_with_direct_fallback(client, url)
                    ensure_same_host(resp, url)
                    resp.raise_for_status()
                    if "pdf" in resp.headers.get("content-type", "").lower() or resp.content[:5].startswith(b"%PDF"):
                        text, pages = ocr_pdf_text(resp.content, dpi=dpi, max_pages=max_pages)
                        method = "rapidocr_ocr" if text else "empty_after_ocr"
                    else:
                        method = "not_pdf"
                except PortalMovedError:
                    raise  # portal gone (#394): stop, don't mark every row ocr_error
                except Exception as exc:  # noqa: BLE001 — one bad PDF must not abort the run
                    logger.warning("OCR failed id-sha={} {}: {}", url_sha[:12], url, exc)
                    failures += 1
                    _check_breaker(failures, url, exc)
                else:
                    failures = 0

                if text:
                    recovered += 1
                processed += 1
                logger.info("  {:<7} {} pages={} chars={} ({})", doc_type, meeting_date, pages, len(text), method)
                if not dry_run:
                    with conn, conn.cursor() as cur:
                        cur.execute(_OCR_UPDATE, (
                            text or None, len(text) if text else 0,
                            len(text.split()) if text else 0, pages, method,
                            jurisdiction_id, url_sha,
                        ))
                if sleep:
                    time.sleep(sleep)
        return processed, recovered
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Extract agenda/minutes PDF text into bronze.")
    p.add_argument("--jurisdiction-id", required=True)
    p.add_argument("--doc-types", default="agenda,minutes", help="comma list: agenda,minutes")
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--sleep", type=float, default=0.25)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--ocr", action="store_true",
                   help="OCR pass: re-process rows left 'empty_needs_ocr'/'error' (scanned PDFs) "
                        "via RapidOCR. Install with packages/scrapers[ocr].")
    p.add_argument("--ocr-dpi", type=int, default=200, help="render DPI for OCR (default 200)")
    p.add_argument("--ocr-max-pages", type=int, default=30, help="cap pages OCR'd per PDF (default 30)")
    args = p.parse_args(argv)
    try:
        return _run(args)
    except PortalUnavailableError as exc:
        logger.error("{} Stopped early; text already extracted is kept.", exc)
        return 2


def _run(args: argparse.Namespace) -> int:
    if args.ocr:
        processed, recovered = run_ocr(
            args.jurisdiction_id, dsn=_resolve_dsn(), limit=args.limit, sleep=args.sleep,
            dpi=args.ocr_dpi, max_pages=args.ocr_max_pages, dry_run=args.dry_run,
        )
        logger.success(
            "OCR: processed {} scanned docs; recovered text from {} ({:.0f}%).",
            processed, recovered, (100.0 * recovered / processed) if processed else 0.0,
        )
        return 0

    doc_types = [d.strip() for d in args.doc_types.split(",") if d.strip()]
    extracted, with_text = extract(
        args.jurisdiction_id, doc_types=doc_types, dsn=_resolve_dsn(),
        limit=args.limit, sleep=args.sleep, dry_run=args.dry_run,
    )
    logger.success(
        "Processed {} PDFs; extracted text from {} ({:.0f}%). Empty/scanned flagged 'empty_needs_ocr'.",
        extracted, with_text, (100.0 * with_text / extracted) if extracted else 0.0,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
