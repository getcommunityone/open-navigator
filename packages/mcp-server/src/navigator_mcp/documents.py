"""Read page ranges of agenda and minutes PDFs, fetched through the API's document proxy.

The PDFs sit on each government's own site (SuiteOne, CivicClerk, Legistar, ...). ``/api/document/proxy`` serves
them, so the MCP server still talks only to the CommunityOne Navigator API. Pages are returned as
markdown with a ``## Page N`` heading per page, so an answer can cite the page. pypdf (BSD) reads them: PyMuPDF
is AGPL, which a hosted service would have to honour.
"""

from __future__ import annotations

from typing import Any

from navigator_mcp.api import APIError, NavigatorAPI

MAX_PAGES_PER_CALL = 10
MAX_CHARS = 40_000


def read_pdf_pages(pdf: bytes, start_page: int, end_page: int | None) -> dict[str, Any]:
    """Text of pages ``start_page``..``end_page`` (1-based, inclusive), capped at MAX_PAGES_PER_CALL / MAX_CHARS."""
    import io

    from pypdf import PdfReader
    from pypdf.errors import PyPdfError

    try:
        doc = PdfReader(io.BytesIO(pdf))
        total = len(doc.pages)
    except Exception as err:  # not a PDF, or corrupt
        raise APIError(f"not a readable PDF ({err.__class__.__name__})") from err
    start = max(1, start_page)
    end = min(
        total,
        end_page or start + MAX_PAGES_PER_CALL - 1,
        start + MAX_PAGES_PER_CALL - 1,
    )
    parts: list[str] = []
    empty: list[int] = []
    truncated = False
    size = 0
    for n in range(start, end + 1):
        try:
            text = (doc.pages[n - 1].extract_text() or "").strip()
        except (
            PyPdfError,
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
        ):  # one bad page must not lose the rest
            text = ""
        if not text:
            empty.append(n)
        chunk = f"## Page {n}\n\n{text or '(no text layer on this page; it may be a scan)'}\n"
        if size + len(chunk) > MAX_CHARS:
            truncated = True
            end = n - 1
            break
        parts.append(chunk)
        size += len(chunk)
    return {
        "page_count": total,
        "start_page": start,
        "end_page": end,
        "pages_without_text": empty,
        "truncated": truncated,
        "markdown": "\n".join(parts),
    }


def fetch_document_pages(
    api: NavigatorAPI, document_url: str, start_page: int, end_page: int | None
) -> dict[str, Any]:
    if not document_url.startswith(("https://", "http://")):
        raise APIError("document_url must be the http(s) URL a search result gave")
    try:
        pdf = api.get_bytes("/api/document/proxy", {"url": document_url})
    except APIError as err:
        raise APIError(
            f"Could not fetch the document through CommunityOne Navigator ({err}). The government's site may be down or "
            f"the link retired; open document_url directly: {document_url}"
        ) from err
    out = read_pdf_pages(pdf, start_page, end_page)
    out["document_url"] = document_url
    return out
