"""New York city and village websites and office contacts from the NY Conference of Mayors -> ``cities.json`` (#2789).

https://www.nycom.org/about/city-village-directory lists every member city and village (name, type, population,
county); each links to ``municipality?muni=<id>``, which shows the website and the office's mailing address, phone
and fax (official contacts; the pages name no person). Each row is resolved to its Census place by name and type
(city lsad 25, village 47). Polite: ``open-navigator``, one request at a time at least 2 s apart, detail pages cached
so a re-run resumes, stop on 403/429/bot check. robots.txt allows ``/about``; the terms don't forbid reading.

    python -m ingestion.leagueofcities.nycom [--limit N]
"""

from __future__ import annotations

import argparse
import re

from dotenv import load_dotenv
from loguru import logger

from ingestion.leagueofcities.assoc_common import (
    LEAGUE_DIR,
    ROOT,
    GeoidIndex,
    Polite,
    Refused,
    text_of,
    write_cities,
)

BASE = "https://www.nycom.org"
LIST_URL = BASE + "/about/city-village-directory"
CACHE = LEAGUE_DIR / "NY" / "nycom_detail"
LSAD = {"CITY": "25", "VILLAGE": "47"}


def parse_list(page: str) -> list[dict]:
    """name, type, population, county and detail URL for each member row."""
    out = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.DOTALL | re.IGNORECASE):
        link = re.search(
            r"""href=['"](/about/city-village-directory/municipality\?muni=(\d+))['"]""",
            row,
        )
        cells = [
            text_of(c)
            for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.DOTALL | re.IGNORECASE)
        ]
        if not link or len(cells) < 4:
            continue
        pop = cells[2].replace(",", "")
        out.append(
            {
                "name": cells[0],
                "type": cells[1].upper(),
                "population": int(pop) if pop.isdigit() else None,
                "county": cells[3],
                "muni_id": link.group(2),
                "url": BASE + link.group(1),
            }
        )
    return out


def _li(page: str, cls: str) -> str | None:
    m = re.search(
        rf"""<li class=['"]{cls}['"]>(.*?)</li>""", page, re.DOTALL | re.IGNORECASE
    )
    if not m:
        return None
    return re.sub(r"^[A-Za-z ]+:\s*", "", text_of(m.group(1))).strip() or None


def parse_detail(page: str) -> dict:
    site = None
    m = re.search(
        r"""<li class=['"]label_website['"]>(.*?)</li>""",
        page,
        re.DOTALL | re.IGNORECASE,
    )
    if m:
        href = re.search(r"""href=['"]([^'"]+)['"]""", m.group(1))
        site = (href.group(1) if href else "").strip() or None
    if site and not re.match(r"https?://", site, re.IGNORECASE):
        site = "http://" + site if "." in site else None
    addr = None
    m = re.search(
        r"""<li class=['"]street['"]>.*?<div>(.*?)</div>""",
        page,
        re.DOTALL | re.IGNORECASE,
    )
    if m:
        parts = [text_of(p) for p in re.split(r"<br\s*/?>", m.group(1))]
        addr = ", ".join(p for p in parts if p) or None
    return {
        "website": site,
        "address": addr,
        "phone": _li(page, "label_phone"),
        "fax": _li(page, "label_fax"),
    }


def to_league_row(item: dict, detail: dict, geoid: str | None) -> dict:
    return {
        "name": item["name"],
        "population": item["population"],
        "county": item["county"],
        "mayor": None,
        "website": detail["website"],
        "phone": detail["phone"],
        "email": None,
        "address": detail["address"],
        "municipality_type": item["type"].lower(),
        "source_url": item["url"],
        "league_profile_url": item["url"],
        "source_kind": "member_detail",
        "source_detail": None,
        "census_geoid": geoid,
        "raw_row": [
            ["type", item["type"]],
            ["county", item["county"]],
            ["fax", detail["fax"]],
        ],
        "state_usps": "NY",
        "alternate_names": [],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--limit",
        type=int,
        help="read only the first N members (trial; writes nothing)",
    )
    args = ap.parse_args(argv)
    load_dotenv(ROOT / ".env")
    p = Polite()
    items = parse_list(p.get(LIST_URL))
    logger.info("NYCOM lists {:,} members", len(items))
    if args.limit:
        items = items[: args.limit]
    idx = GeoidIndex.load("NY")
    CACHE.mkdir(parents=True, exist_ok=True)
    rows = []
    for item in items:
        cache = CACHE / f"{item['muni_id']}.html"
        if cache.exists():
            page = cache.read_text(errors="replace")
        else:
            try:
                page = p.get(item["url"])
            except Refused as exc:
                logger.error("{}", exc)
                break
            cache.write_text(page)
        lsad = LSAD.get(item["type"])
        geoid = idx.municipality(item["name"], lsad) if lsad else None
        rows.append(to_league_row(item, parse_detail(page), geoid))
    if args.limit:
        for r in rows:
            logger.info(
                "{} | {} | {} | {}",
                r["name"],
                r["website"],
                r["phone"],
                r["census_geoid"],
            )
        return 0
    write_cities("NY", "New York", "New York Conference of Mayors", BASE, rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
