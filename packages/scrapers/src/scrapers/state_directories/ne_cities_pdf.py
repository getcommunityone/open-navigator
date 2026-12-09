"""City and village websites from Nebraska's "Cities and Villages" PDF (#2555).

nebraska.gov's directory page failed to connect from both lines. The Secretary of State publishes
https://sos.nebraska.gov/sites/default/files/doc/Cities%20and%20Villages.pdf (2019, compiled from the League of
Nebraska Municipalities and the Department of Economic Development). Each row reads
``Name ..... County ..... address ..... phone ..... www.site``. This module files the rows as a page of
``<a href="site">Name</a>`` links for the usual loader and matcher. It is dated 2019, so a site may have moved; the
matcher only adds it as one candidate, ranked with the other state directories.

    python -m scrapers.state_directories.ne_cities_pdf --file data/cache/state_directories/NE/saved/cities-and-villages-2019.pdf
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from loguru import logger
from pypdf import PdfReader

from scrapers.state_directories.import_saved import import_html
from scrapers.state_directories.nh_officials_pdf import as_html

PDF_URL = "https://sos.nebraska.gov/sites/default/files/doc/Cities%20and%20Villages.pdf"
ROW = re.compile(
    r"^([A-Z][A-Za-z.'’\- ]+?)\s*\.{2,}.*?((?:https?://)?www\.[A-Za-z0-9.\-]+(?:/\S*)?)\s*$"
)


def city_websites(pdf: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for page in PdfReader(str(pdf)).pages:
        for line in (page.extract_text() or "").splitlines():
            m = ROW.match(line.strip())
            if m:
                site = m.group(2)
                out.setdefault(
                    m.group(1).strip(),
                    site if site.startswith("http") else "https://" + site,
                )
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--file", required=True, type=Path)
    args = ap.parse_args(argv)
    pdf = args.file.expanduser()
    sites = city_websites(pdf)
    dest = import_html(
        "NE",
        PDF_URL,
        as_html(sites).replace(
            "Municipal Officials in New Hampshire", "Nebraska Cities and Villages"
        ),
        pdf,
    )
    logger.success(
        "NE: {} city and village websites, filed as {}", len(sites), dest.name
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
