"""Text from a PDF measure list (#2110): many states and counties post their ballot measures, or a sample ballot, only
as a PDF. The finder scores it and the validator matches past measures in it, the same as an HTML page.

``pdf_text`` reads at most ``MAX_PDF_BYTES`` and ``MAX_PDF_PAGES`` pages, with ``pypdf`` (BSD; in requirements.txt). It
never raises: a file too big, encrypted, broken or with no text layer (a scan) gives ``""``, which counts as a page
with no measures. Nothing here fetches; ``find.PoliteFetcher`` hands it the bytes it already fetched politely.
"""

from __future__ import annotations

import io
import re

from loguru import logger

MAX_PDF_BYTES = 15_000_000
MAX_PDF_PAGES = 60
_PDF_PATH = re.compile(r"\.pdf$", re.IGNORECASE)


def is_pdf(content_type: str, url: str = "", head: bytes = b"") -> bool:
    """A PDF by its content type, or (for a server that says ``application/octet-stream``) by its path or its first
    bytes."""
    ctype = (content_type or "").split(";", 1)[0].strip().lower()
    if ctype == "application/pdf":
        return True
    if ctype in ("", "application/octet-stream", "binary/octet-stream", "application/x-pdf"):
        return head.startswith(b"%PDF-") or bool(_PDF_PATH.search(url.split("?", 1)[0]))
    return False


def pdf_text(data: bytes, *, max_pages: int = MAX_PDF_PAGES, max_bytes: int = MAX_PDF_BYTES) -> str:
    """The PDF's text, whitespace collapsed, or ``""`` when it can't be read."""
    if not data or len(data) > max_bytes:
        if data:
            logger.info("PDF of {:,} bytes is over the {:,}-byte limit; not read", len(data), max_bytes)
        return ""
    if data.lstrip()[:5] != b"%PDF-":
        return ""
    try:
        from pypdf import PdfReader
    except ImportError:  # pragma: no cover - pypdf is in requirements.txt
        logger.warning("pypdf is not installed; PDF not read")
        return ""
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            return ""
        parts = []
        for page in reader.pages[:max_pages]:
            parts.append(page.extract_text() or "")
    except Exception as exc:  # noqa: BLE001 - a broken PDF is a page with no text, never a crash
        logger.debug("PDF not readable: {}", type(exc).__name__)
        return ""
    return " ".join(" ".join(parts).split())
