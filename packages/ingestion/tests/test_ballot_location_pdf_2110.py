"""#2110: PDF measure lists. The finder scores a PDF and the validator matches past measures in it, like an HTML page.

PDFs are built in the test (one page, Helvetica text): no network, and every measure and place is made up.
"""

from __future__ import annotations

import httpx
from ingestion.ballot_locations import find, pdf, validate
from ingestion.ballot_locations.find import Page, PoliteFetcher, find_candidates
from ingestion.ballot_locations.matching import MeasureCase, match_case


def make_pdf(*lines: str) -> bytes:
    """A minimal one-page PDF whose text layer holds ``lines``."""
    ops = ["BT", "/F1 12 Tf", "72 720 Td", "14 TL"]
    for line in lines:
        esc = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        ops.append(f"({esc}) Tj T*")
    ops.append("ET")
    stream = "\n".join(ops).encode("latin-1")
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


LIST_PDF = make_pdf(
    "2024 General Election - Statewide Ballot Measures",
    "Amendment 1: Testland road fund for county bridges",
    "Amendment 2: Test schools lottery (for scholarships)",
)


def test_pdf_text_reads_the_text_layer() -> None:
    text = pdf.pdf_text(LIST_PDF)
    assert "Amendment 1" in text and "Testland road fund" in text and "2024" in text


def test_pdf_text_never_raises() -> None:
    assert pdf.pdf_text(b"") == ""
    assert pdf.pdf_text(b"<html>not a pdf</html>") == ""
    assert pdf.pdf_text(b"%PDF-1.4 truncated garbage") == ""
    assert pdf.pdf_text(LIST_PDF, max_bytes=100) == ""  # over the limit: not read


def test_is_pdf_by_type_path_or_magic() -> None:
    assert pdf.is_pdf("application/pdf; charset=binary")
    assert pdf.is_pdf("application/octet-stream", "https://x.test.gov/a/list.PDF?v=2")
    assert pdf.is_pdf("", head=b"%PDF-")
    assert not pdf.is_pdf("text/html", "https://x.test.gov/a.pdf")
    assert not pdf.is_pdf("application/octet-stream", "https://x.test.gov/a.zip", b"PK\x03\x04")


def test_polite_fetcher_returns_a_pdfs_text() -> None:
    routes = {
        "https://www.sos.test.gov/robots.txt": httpx.Response(200, text=""),
        "https://www.sos.test.gov/files/measures.pdf": httpx.Response(
            200, headers={"content-type": "application/pdf"}, content=LIST_PDF
        ),
    }
    f = PoliteFetcher(
        ["sos.test.gov"],
        min_delay=0,
        transport=httpx.MockTransport(lambda r: routes.get(str(r.url), httpx.Response(404))),
    )
    page = f("https://www.sos.test.gov/files/measures.pdf")
    assert page.status == 200 and page.html == "" and "Amendment 2" in page.text


HOME = "https://www.sos.test.gov/"


class PdfSite:
    def __init__(self, n_pdfs: int = 1) -> None:
        links = "".join(f'<a href="/files/ballot-measures-{i}.pdf">Ballot measures {i} (PDF)</a>' for i in range(n_pdfs))
        self.pages = {HOME: f"<p>Elections</p>{links}"}
        self.calls: list[str] = []

    def __call__(self, url: str) -> Page:
        self.calls.append(url)
        if url.endswith(".pdf"):
            return Page(url, 200, "", pdf.pdf_text(LIST_PDF))
        html = self.pages.get(url)
        return Page(url, 200 if html else 404, html or "")


def test_finder_ranks_a_pdf_measure_list() -> None:
    got = find_candidates("state:TS", [HOME], PdfSite())
    assert got[0].url == "https://www.sos.test.gov/files/ballot-measures-0.pdf"
    assert got[0].page_score > 0


def test_finder_reads_at_most_max_pdfs() -> None:
    site = PdfSite(n_pdfs=8)
    find_candidates("state:TS", [HOME], site, max_pdfs=3)
    assert sum(u.endswith(".pdf") for u in site.calls) == 3


def test_validator_matches_a_measure_in_a_pdf() -> None:
    texts = validate.fetch_texts(["https://www.sos.test.gov/files/ballot-measures-0.pdf"], PdfSite())
    case = MeasureCase(key="ts-2024-1", title="Testland road fund for county bridges", year=2024, label="Amendment 1")
    m = match_case(case, next(iter(texts.values())))
    assert m.matched


def test_page_content_pdf_has_no_links() -> None:
    links, text = find.page_content(Page("https://x.test.gov/a.pdf", 200, "", "Amendment 1"))
    assert links == [] and text == "Amendment 1"


def test_polite_fetcher_never_reads_past_the_pdf_cap(monkeypatch) -> None:
    monkeypatch.setattr(find, "MAX_PDF_BYTES", 1000)
    big = LIST_PDF + b"%" * 5000
    routes = {
        "https://www.sos.test.gov/robots.txt": httpx.Response(200, text=""),
        "https://www.sos.test.gov/big.pdf": httpx.Response(200, headers={"content-type": "application/pdf"}, content=big),
    }
    f = PoliteFetcher(
        ["sos.test.gov"],
        min_delay=0,
        transport=httpx.MockTransport(lambda r: routes.get(str(r.url), httpx.Response(404))),
    )
    page = f("https://www.sos.test.gov/big.pdf")
    assert page.status == 200 and page.text == ""


def test_the_best_pdfs_are_the_ones_fetched() -> None:
    class Site(PdfSite):
        def __init__(self) -> None:
            super().__init__(n_pdfs=0)
            self.pages[HOME] = (
                '<a href="/files/minutes.pdf">Election minutes</a>'
                '<a href="/files/ballot-measures.pdf">Statewide ballot measures and constitutional amendments</a>'
            )

    site = Site()
    find_candidates("state:TS", [HOME], site, max_pdfs=1)
    assert [u for u in site.calls if u.endswith(".pdf")] == ["https://www.sos.test.gov/files/ballot-measures.pdf"]
