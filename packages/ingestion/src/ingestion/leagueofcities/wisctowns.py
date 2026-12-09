"""Wisconsin town websites from the Wisconsin Towns Association list -> league ``cities.json`` for WI (#2789).

https://www.wisctowns.com/resources/town-websites/ is one public HTML table: town, county, website. Town names repeat
across counties (Adams in Adams, Green and Juneau counties), so each row is resolved to its Census town (an active
county subdivision) by name and county: the county's 5-digit GEOID prefixes the town's 10-digit GEOID. One request,
as ``open-navigator``; robots.txt allows the page and the site's terms don't forbid reading it.

    python -m ingestion.leagueofcities.wisctowns
"""

from __future__ import annotations

import argparse
import re

from dotenv import load_dotenv

from ingestion.leagueofcities.assoc_common import (
    ROOT,
    GeoidIndex,
    Polite,
    text_of,
    write_cities,
)

URL = "https://www.wisctowns.com/resources/town-websites/"


def parse_table(page: str) -> list[dict]:
    """(town, county, website) for every data row of the table."""
    out = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.DOTALL | re.IGNORECASE):
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.DOTALL | re.IGNORECASE)
        if len(cells) < 3:
            continue
        town, county = text_of(cells[0]), text_of(cells[1])
        href = re.search(r"""href=['"]([^'"]+)['"]""", cells[2])
        site = (href.group(1) if href else text_of(cells[2])).strip()
        site = re.sub(r"^//", "", site)
        if site and not re.match(r"https?://", site, re.IGNORECASE):
            site = "https://" + site if "." in site else ""
        if town:
            out.append({"town": town, "county": county, "website": site or None})
    return out


_COUNTY_HOST = re.compile(
    r"^(www\.)?(co\.[a-z]+\.wi\.us|[a-z]+county(wi)?\.(wi\.)?gov)$", re.IGNORECASE
)


def county_page_for_town(url: str | None, town: str) -> bool:
    """True when ``url`` is a county government's site but not a page about this town (the list gives some towns
    their county's home page, e.g. co.pierce.wi.us); a town page on the county's site (/townofgrant) is kept.
    Menominee town and county are one government, so its county site stays."""
    if not url:
        return False
    m = re.match(r"^https?://([^/?#]+)(.*)$", url, re.IGNORECASE)
    if not m or not _COUNTY_HOST.match(m.group(1)):
        return False
    if town.strip().lower() == "menominee":
        return False
    key = re.sub(r"[^a-z0-9]", "", town.lower())
    return key not in re.sub(r"[^a-z0-9]", "", m.group(2).lower())


def to_league_rows(parsed: list[dict], idx: GeoidIndex | None) -> list[dict]:
    rows = []
    for r in parsed:
        # The list also names a few villages ("Vil Of Adell"): match those to the Census village (lsad 47).
        vil = re.match(r"^vil\.?\s+of\s+(.+)$", r["town"], re.IGNORECASE)
        if vil:
            name, kind = vil.group(1).strip(), "village"
            geoid = idx.municipality(name, "47") if idx else None
        else:
            name, kind = r["town"], "town"
            geoid = idx.township_in_county(name, r["county"]) if idx else None
        website = None if county_page_for_town(r["website"], name) else r["website"]
        rows.append(
            {
                "name": f"{kind.title()} of {name}",
                "population": None,
                "county": r["county"],
                "mayor": None,
                "website": website,
                "phone": None,
                "email": None,
                "address": None,
                "municipality_type": kind,
                "source_url": URL,
                "league_profile_url": None,
                "source_kind": "association_table",
                "source_detail": f"{r['county']} County",
                "census_geoid": geoid,
                "raw_row": [r["town"], r["county"], r["website"]],
                "state_usps": "WI",
                "alternate_names": [name],
            }
        )
    return rows


def main(argv: list[str] | None = None) -> int:
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args(argv)
    load_dotenv(ROOT / ".env")
    parsed = parse_table(Polite().get(URL))
    write_cities(
        "WI",
        "Wisconsin",
        "Wisconsin Towns Association",
        "https://www.wisctowns.com",
        to_league_rows(parsed, GeoidIndex.load("WI")),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
