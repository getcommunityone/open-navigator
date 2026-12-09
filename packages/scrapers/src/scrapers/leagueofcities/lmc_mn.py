"""League of Minnesota Cities city directory -> league ``cities.json`` for MN (#2757).

https://www.lmc.org/news-publications/publications/city-directory/ embeds
``https://mylmc.lmc.org/cms/cities/citydirectory.aspx``. Searching "All cities" (one ASP.NET form post) returns every
member city, and each ``citydetail.aspx?city=<id>`` page lists the city's Web Site, county and population.

We keep the city's own facts: name, website, county, population, and the city office's official contact (phone, fax,
email, mailing address, office hours, council meeting time; #2774). AGENTS.md allows a government's official contact
details. The pages name no person, and nothing about people is stored.

Polite fetch (AGENTS.md Scraping): identifies as ``open-navigator``, one request at a time at least 2 seconds apart,
stops on 403, 429 or a bot check. LMC's terms (https://www.lmc.org/about/terms-and-conditions/) don't forbid automated
collection; mylmc.lmc.org has no robots.txt. Detail pages are cached, so a re-run resumes.

Run::

    python -m scrapers.leagueofcities.lmc_mn            # writes data/cache/leagueofcities/MN/cities.json
    python -m scrapers.leagueofcities.lmc_mn --limit 5  # a short trial
"""

from __future__ import annotations

import argparse
import html as htmllib
import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx
from dotenv import load_dotenv
from loguru import logger

ROOT = Path(__file__).resolve().parents[5]
OUT_DIR = ROOT / "data" / "cache" / "leagueofcities" / "MN"
PAGE_CACHE = OUT_DIR / "lmc_detail"
BASE = "https://mylmc.lmc.org/cms/cities/"
DIRECTORY = BASE + "citydirectory.aspx"
RESULTS = BASE + "citystatus.aspx"
MIN_INTERVAL_S = 2.0
BOT_MARKERS = (
    "just a moment",
    "cf-challenge",
    "g-recaptcha",
    "hcaptcha",
    "verify you are human",
    "access denied",
)


class Blocked(RuntimeError):
    pass


class Polite:
    def __init__(self, client: httpx.Client):
        self.client = client
        self._last = 0.0

    def request(self, method: str, url: str, **kw) -> str:
        wait = self._last + MIN_INTERVAL_S - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        try:
            resp = self.client.request(method, url, **kw)
        finally:
            self._last = time.monotonic()
        low = resp.text[:5000].lower()
        if resp.status_code in (403, 429) or any(m in low for m in BOT_MARKERS):
            raise Blocked(f"{url}: {resp.status_code} or bot check")
        resp.raise_for_status()
        return resp.text


def _text(fragment: str) -> str:
    return htmllib.unescape(
        re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment))
    ).strip()


def parse_results(page: str) -> list[tuple[str, str]]:
    """(city name, detail URL) for every city in the All-cities results."""
    out = []
    for cid, name in re.findall(
        r"""href=['"]citydetail\.aspx\?city=(\d+)['"]>([^<]+)</a>""", page
    ):
        out.append((_text(name), f"{BASE}citydetail.aspx?city={cid}"))
    return out


def _span(page: str, span_id: str) -> str | None:
    m = re.search(
        rf"""<span id=['"]{span_id}['"]>(.*?)</span>""", page, re.DOTALL | re.IGNORECASE
    )
    if not m:
        return None
    return _text(m.group(1)) or None


def parse_detail(page: str) -> dict:
    """Website, county and population from one city detail page, read by span id (nothing about people)."""
    site = None
    m = re.search(
        r"""<span id=['"]lblWebSite['"]>(.*?)</span>""", page, re.DOTALL | re.IGNORECASE
    )
    if m:
        href = re.search(r"""href=['"]([^'"]*)['"]""", m.group(1))
        site = (href.group(1).strip() if href else "") or _text(m.group(1))
    if site and not re.match(r"https?://", site, re.IGNORECASE):
        site = (
            "http://" + site
            if re.match(r"^[\w.-]+\.[a-z]{2,}(/\S*)?$", site, re.IGNORECASE)
            else None
        )
    pop = (_span(page, "lblPopulation") or "").replace(",", "")
    return {
        "website": site or None,
        "county": _span(page, "lblCounty"),
        "population": int(pop) if pop.isdigit() else None,
        **parse_contact(page),
    }


def parse_contact(page: str) -> dict:
    """The city office's official contact, read by span id (#2774)."""
    email = None
    m = re.search(
        r"""<span id=['"]lblEmail['"]>(.*?)</span>""", page, re.DOTALL | re.IGNORECASE
    )
    if m:
        href = re.search(r"mailto:([^'\"?]+)", m.group(1), re.IGNORECASE)
        email = (href.group(1) if href else _text(m.group(1))).strip() or None
    if email and "@" not in email:
        email = None
    city = _span(page, "lblOrgName")
    zip_code = _span(page, "lblZip")
    street = ", ".join(
        x for x in (_span(page, "lblAddrLine1"), _span(page, "lblAddrLine2")) if x
    )
    tail = " ".join(x for x in ("MN", zip_code) if x)
    address = ", ".join(x for x in (street, city, tail) if x) if street else None
    return {
        "phone": _span(page, "lblPhone"),
        "fax": _span(page, "lblFax"),
        "email": email,
        "address": address,
        "zip": zip_code,
        "hours": _span(page, "lblHours"),
        "council_meeting": _span(page, "lblMeetings"),
    }


def search_all(p: Polite) -> str:
    form = p.request("GET", DIRECTORY)
    fields = {
        n: htmllib.unescape(v)
        for n, v in re.findall(
            r'<input type="hidden" name="([^"]+)" id="[^"]*" value="([^"]*)"', form
        )
    }
    pops = [
        re.findall(r'value="([^"]*)"', s)
        for s in re.findall(
            r"<select id=\"Population\d\"[^>]*>(.*?)</select>", form, re.DOTALL
        )
    ]
    fields.update(
        {
            "lstCities": "all",
            "Population1": pops[0][0],
            "Population2": pops[1][-1],
            "Button1": "Search",
        }
    )
    return p.request("POST", RESULTS, data=fields, headers={"Referer": DIRECTORY})


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--limit", type=int, help="only the first N cities (trial)")
    args = ap.parse_args(argv)
    load_dotenv(ROOT / ".env")
    from core_lib.http import honest_user_agent

    PAGE_CACHE.mkdir(parents=True, exist_ok=True)
    p = Polite(
        httpx.Client(
            headers={"User-Agent": honest_user_agent()},
            timeout=30,
            follow_redirects=True,
        )
    )
    cities = parse_results(search_all(p))
    logger.info("LMC directory lists {:,} cities", len(cities))
    if args.limit:
        cities = cities[: args.limit]
    rows, errors = [], []
    for name, url in cities:
        cache = PAGE_CACHE / f"{url.rsplit('=', 1)[1]}.html"
        try:
            page = (
                cache.read_text(errors="replace")
                if cache.exists()
                else p.request("GET", url)
            )
        except Blocked as exc:
            logger.warning("{}; stopping (AGENTS.md)", exc)
            errors.append(str(exc))
            break
        except httpx.HTTPError as exc:
            errors.append(f"{url}: {type(exc).__name__}")
            continue
        if not cache.exists():
            cache.write_text(page)
        d = parse_detail(page)
        rows.append(
            {
                "name": name,
                "population": d["population"],
                "county": d["county"],
                "mayor": None,
                "website": d["website"],
                "phone": d["phone"],
                "email": d["email"],
                "address": d["address"],
                "municipality_type": "city",
                "source_url": url,
                "league_profile_url": url,
                "source_kind": "city_detail",
                "source_detail": None,
                "raw_row": [
                    [k, d[k]]
                    for k in (
                        "county",
                        "population",
                        "website",
                        "phone",
                        "fax",
                        "email",
                        "address",
                        "zip",
                        "hours",
                        "council_meeting",
                    )
                ],
                "state_usps": "MN",
                "alternate_names": [],
            }
        )
    out = OUT_DIR / ("cities.trial.json" if args.limit else "cities.json")
    if (
        not args.limit
        and out.exists()
        and not (OUT_DIR / "cities.2026-05-14.json").exists()
    ):
        out.rename(OUT_DIR / "cities.2026-05-14.json")
    doc = {
        "state_usps": "MN",
        "state_name": "Minnesota",
        "league_organization": "League of Minnesota Cities",
        "league_base_url": "https://www.lmc.org",
        "extracted_at": datetime.now(UTC).isoformat(),
        "extraction_status": "ok" if not errors else "partial",
        "extraction_errors": errors[:20],
        "min_cities_expected": 800,
        "cities": rows,
    }
    out.write_text(json.dumps(doc, indent=1))
    logger.success(
        "{:,} cities, {:,} with a website -> {}",
        len(rows),
        sum(1 for r in rows if r["website"]),
        out,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
