"""Town websites from New Hampshire's "Municipal Officials in New Hampshire" PDF (#2555).

www.nh.gov refuses our crawler (403 over the VPN and from the home line). The owner downloaded the state's own
directory, https://mm.nh.gov/files/uploads/dot/remote-docs/nh-officials-directory.pdf, in their browser. Each town
row has its name in the left column and its website at the same height, as a link. This module pairs them and files
them as a page of ``<a href="website">Town</a>`` links, so the usual loader and matcher
(``ingestion.state_directories.links`` -> ``int_state_directory_jurisdiction_url``) read it. Officials' names and
emails in the PDF are not read.

    python -m scrapers.state_directories.nh_officials_pdf --file ~/Downloads/nh-officials-directory.pdf
"""

from __future__ import annotations

import argparse
import html as htmllib
from pathlib import Path

from loguru import logger
from pypdf import PdfReader

from scrapers.state_directories.import_saved import import_html

PDF_URL = "https://mm.nh.gov/files/uploads/dot/remote-docs/nh-officials-directory.pdf"
NAME_MAX_X = 110  # the town-name column
SITE_MIN_X, SITE_MAX_X = 200, 320  # the website column
ROW_TOLERANCE = 9  # points between a town name's baseline and its link


def town_websites(pdf: Path) -> dict[str, str]:
    """Town name -> website, one per town, from the PDF's link annotations."""
    out: dict[str, str] = {}
    for page in PdfReader(str(pdf)).pages:
        names: list[tuple[float, str]] = []

        def visit(text, _cm, tm, _font, _size, names=names):
            t = (text or "").strip()
            if t and tm[4] < NAME_MAX_X and t[0].isupper() and not t[0].isdigit():
                names.append((tm[5], t))

        page.extract_text(visitor_text=visit)
        for annot in page.get("/Annots") or []:
            obj = annot.get_object()
            uri = (obj.get("/A") or {}).get("/URI")
            if not isinstance(uri, str) or not uri.lower().startswith(("http://", "https://")):
                continue
            x0, y0 = float(obj["/Rect"][0]), float(obj["/Rect"][1])
            if not SITE_MIN_X <= x0 <= SITE_MAX_X:
                continue
            near = [(abs(y - y0), n) for y, n in names if abs(y - y0) <= ROW_TOLERANCE]
            if near:
                name = min(near)[1]
                out.setdefault(name, uri.strip())
    return out


def as_html(sites: dict[str, str]) -> str:
    rows = "\n".join(
        f'<li><a href="{htmllib.escape(u, quote=True)}">{htmllib.escape(n)}</a></li>' for n, u in sorted(sites.items())
    )
    return f"<html><body><h1>Municipal Officials in New Hampshire</h1><ul>\n{rows}\n</ul></body></html>\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--file", required=True, type=Path)
    args = ap.parse_args(argv)
    pdf = args.file.expanduser()
    sites = town_websites(pdf)
    dest = import_html("NH", PDF_URL, as_html(sites), pdf)
    logger.success("NH: {} town websites from the officials directory, filed as {}", len(sites), dest.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
