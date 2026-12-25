"""Load government programs that help people start or grow a business, from the agencies' own pages (#2836).

    python -m ingestion.business_programs.load --dry-run
    python -m ingestion.business_programs.load

* Federal: ``FEDERAL`` names each program, its official page and the sentence that page uses to describe it. A program is
  saved only when the page still holds that sentence, word for word, so a description can't drift from its source.
* States: NIST's official list of Manufacturing Extension Partnership centers. Center directors' names, phones and street
  addresses are on that page and are not read.

One request at a time, 3 seconds apart, as open-navigator. A refusal (403, 429 or a bot check) stops that host. A program
that can't be confirmed keeps its older row and date; nothing is deleted. The mart drops rows not confirmed lately.
"""

from __future__ import annotations

import argparse
import html
import re
import time
from typing import Any, NamedTuple
from urllib.parse import urlsplit

import httpx
from core_lib.http import USER_AGENT  # the one open-navigator identity (#3561)
from loguru import logger
from sqlalchemy import text

from ..census.states import US_STATES
from ..pgutil import get_engine

TABLE = "bronze.bronze_business_program"
MEP_LIST = "https://www.nist.gov/mep/centers/quick-list"
MEP_AGENCY = "National Institute of Standards and Technology"
DELAY_S = 3.0
# Fewer than this means the list's layout changed: save none of it. NIST lists a center for each state and Puerto Rico.
MIN_CENTERS = 45


class Program(NamedTuple):
    program_id: str
    name: str
    agency: str
    url: str
    description: str


_SBA = "Small Business Administration"
_TREASURY = "Department of the Treasury"
_CERT = "https://www.sba.gov/certifications/"
_PARTNERS = "https://www.sba.gov/counseling/local-assistance/resource-partners/"

FEDERAL: tuple[Program, ...] = (
    Program("sba-7a-loans", "7(a) loans", _SBA, "https://www.sba.gov/loans/7a-loans/",
            "The 7(a) loan program is SBA's primary business loan program for providing financial assistance to small "
            "businesses."),
    Program("sba-504-loans", "504 loans", _SBA, "https://www.sba.gov/loans/504-loans/",
            "The 504 loan program provides long-term, fixed rate financing for major fixed assets that promote business "
            "growth and job creation."),
    Program("sba-microloans", "Microloans", _SBA, "https://www.sba.gov/loans/microloans/",
            "The microloan program provides loans up to $50,000 to help small businesses and certain not-for-profit "
            "childcare centers start up and expand."),
    Program("sba-surety-bonds", "Surety bonds", _SBA,
            "https://www.sba.gov/loans/additional-funding-opportunities/surety-bonds/",
            "Surety bonds help small businesses win contracts by providing the customer with a guarantee that the work "
            "will be completed."),
    Program("sba-hubzone", "HUBZone program", _SBA, f"{_CERT}#hubzone",
            "The government limits competition for certain contracts to businesses in historically underutilized "
            "business zones."),
    Program("sba-8a", "8(a) Business Development program", _SBA, f"{_CERT}#8a-program",
            "Businesses that participate in the program receive training and technical assistance designed to strengthen "
            "their ability to compete effectively in the American economy."),
    Program("sba-wosb", "Women-Owned Small Business Federal Contract program", _SBA, f"{_CERT}#women-owned",
            "To help provide a level playing field for women business owners, the government limits competition for "
            "certain contracts to businesses that participate in the Women-Owned Small Business (WOSB) Federal Contract "
            "program."),
    Program("sba-sbdc", "Small Business Development Centers", _SBA, f"{_PARTNERS}#sbdcs",
            "Small Business Development Centers provide counseling and training to small businesses including working "
            "with SBA to develop and provide informational tools to support business start-ups and existing business "
            "expansion."),
    Program("sba-score", "SCORE business mentoring", _SBA, f"{_PARTNERS}#score-business-mentoring",
            "SCORE, the nation's largest network of volunteer, expert business mentors, is dedicated to helping small "
            "businesses plan, launch, manage and grow."),
    Program("sba-wbc", "Women's Business Centers", _SBA, f"{_PARTNERS}#womens-centers",
            "WBCs provide free, to low-cost counseling and training and focus on women who want to start, grow, and "
            "expand their small business."),
    Program("sba-vboc", "Veterans Business Outreach Centers", _SBA, f"{_PARTNERS}#veterans-business-outreach-centers",
            "The Veterans Business Outreach Center (VBOC) program offers resources to veterans, service members, and "
            "military spouses who are interested in starting or growing a small business."),
    Program("sbir-sttr", "Small Business Innovation Research and Technology Transfer (SBIR/STTR)", _SBA,
            "https://www.sbir.gov/about",
            "The SBIR/STTR programs are an important source of early-stage technology funding for small businesses."),
    Program("treasury-ssbci", "State Small Business Credit Initiative", _TREASURY,
            "https://home.treasury.gov/policy-issues/small-business-programs/"
            "state-small-business-credit-initiative-ssbci",
            "The State Small Business Credit Initiative (SSBCI) is a nearly $10 billion program to support small "
            "businesses and entrepreneurship in communities across the United States by providing capital and technical "
            "assistance."),
    Program("treasury-cdfi", "Community Development Financial Institutions Program", _TREASURY,
            "https://www.cdfifund.gov/programs-training/programs/cdfi-program",
            "The CDFI Program uses monetary Awards and training opportunities to invest in and build the capacity of "
            "CDFIs, empowering them to grow, achieve organizational sustainability, and drive community "
            "revitalization."),
    Program("irs-opportunity-zones", "Opportunity Zones", "Internal Revenue Service",
            "https://www.irs.gov/credits-deductions/businesses/opportunity-zones",
            "Opportunity Zones are an economic development tool that allows people to invest in distressed areas in the "
            "United States."),
    Program("exim", "Export-Import Bank of the United States", "Export-Import Bank of the United States",
            "https://www.exim.gov/about",
            "The Export-Import Bank of the United States (EXIM) is the official export credit agency of the United "
            "States."),
    Program("nist-mep", "Manufacturing Extension Partnership", MEP_AGENCY, "https://www.nist.gov/mep",
            "The program's primary mission is to strengthen and empower small and medium-sized U.S. manufacturers "
            "through state-designated MEP Centers located across the U.S."),
)

_STATE_CODES = {name: code for code, name, _fips in US_STATES}  # the states, DC and Puerto Rico

_COLUMNS = ("program_id", "name", "agency", "level", "state_code", "description", "website_url", "source_url")
_DDL = (
    "CREATE SCHEMA IF NOT EXISTS bronze",
    f"""CREATE TABLE IF NOT EXISTS {TABLE} (
        program_id TEXT PRIMARY KEY, name TEXT NOT NULL, agency TEXT NOT NULL, level TEXT NOT NULL, state_code TEXT,
        description TEXT NOT NULL, website_url TEXT NOT NULL, source_url TEXT NOT NULL,
        fetched_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )""",
)
_UPSERT = text(
    f"INSERT INTO {TABLE} ({', '.join(_COLUMNS)}, fetched_at) VALUES ({', '.join(':' + c for c in _COLUMNS)}, now()) "
    f"ON CONFLICT (program_id) DO UPDATE SET {', '.join(f'{c} = EXCLUDED.{c}' for c in _COLUMNS[1:])}, "
    "fetched_at = EXCLUDED.fetched_at"
)

_HEADING = re.compile(r"<h3[^>]*>\s*<span>\s*([^:<]+):\s*<a [^>]*href=\"([^\"]+)\"[^>]*>(.*?)</a>", re.DOTALL)
_OUTSIDE_LINK = re.compile(r"<a [^>]*href=\"(https?://(?![^\"/]*\bnist\.gov)[^\"]+)\"")


def plain(markup: str) -> str:
    """The words a reader sees: no tags, straight quotes, single spaces."""
    body = re.sub(r"(?s)<(script|style)\b.*?</\1>", " ", markup)
    words = html.unescape(re.sub(r"<[^>]+>", " ", body)).replace("\u2019", "'").replace("\u2018", "'")
    return re.sub(r"\s+([.,;:])", r"\1", re.sub(r"\s+", " ", words)).strip()


def federal_row(program: Program, page: str) -> dict[str, Any] | None:
    """The program's row, or None when its page no longer says the sentence we quote."""
    if plain(program.description) not in plain(page):
        return None
    return {"program_id": program.program_id, "name": program.name, "agency": program.agency, "level": "federal",
            "state_code": None, "description": program.description, "website_url": program.url,
            "source_url": program.url}


def state_rows(page: str) -> list[dict[str, Any]]:
    """One row per center on NIST's list. A center with no website of its own links to its NIST page."""
    heads = list(_HEADING.finditer(page))
    rows = []
    for i, head in enumerate(heads):
        state = plain(head[1])
        code = _STATE_CODES.get(state)
        if code is None:
            logger.warning("MEP list: no state called {!r}", state)
            continue
        block = page[head.end(): heads[i + 1].start() if i + 1 < len(heads) else head.end() + 3000]
        site = _OUTSIDE_LINK.search(block)
        rows.append({
            "program_id": f"nist-mep-{urlsplit(head[2]).path.rstrip('/').rsplit('/', 1)[-1]}",
            "name": plain(head[3]), "agency": MEP_AGENCY, "level": "state", "state_code": code,
            "description": f"{state}'s center in the Manufacturing Extension Partnership, a national network that works "
                           "with small and medium-sized manufacturers.",
            "website_url": html.unescape(site[1]) if site else f"https://www.nist.gov{urlsplit(head[2]).path}",
            "source_url": MEP_LIST,
        })
    return rows


def read_pages(client: httpx.Client, urls: list[str], delay: float = DELAY_S) -> dict[str, str]:
    """Each page once. A host that refuses is not asked again."""
    pages: dict[str, str] = {}
    refused: set[str] = set()
    for url in urls:
        host = urlsplit(url).netloc
        if host in refused:
            continue
        answer = None
        for _ in range(2):  # one more try when the connection drops; never after an answer
            try:
                answer = client.get(url)
            except httpx.HTTPError as err:
                logger.warning("{} did not load: {}", url, err)
            time.sleep(delay)
            if answer is not None:
                break
        if answer is None:
            continue
        if answer.status_code in (403, 429) or "<title>Just a moment" in answer.text:
            refused.add(host)
            logger.warning("{} refused us ({}); not asking it again", host, answer.status_code)
        elif answer.status_code == 200:
            pages[url] = answer.text
        else:
            logger.warning("{} answered {}", url, answer.status_code)
    return pages


def fetch(client: httpx.Client, delay: float = DELAY_S) -> list[dict[str, Any]]:
    urls = list(dict.fromkeys([*(p.url.split("#")[0] for p in FEDERAL), MEP_LIST]))
    pages = read_pages(client, urls, delay)
    rows = []
    for program in FEDERAL:
        page = pages.get(program.url.split("#")[0])
        row = federal_row(program, page) if page is not None else None
        if row:
            rows.append(row)
        elif page is not None:
            logger.warning("{}: its page no longer says our description; not refreshed", program.program_id)
    centers = state_rows(pages.get(MEP_LIST, ""))
    if len(centers) < MIN_CENTERS:
        logger.warning("only {} MEP centers read (expected {}+); none saved", len(centers), MIN_CENTERS)
        centers = []
    return rows + centers


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Load government programs that help businesses into bronze")
    parser.add_argument("--dry-run", action="store_true", help="read the pages, save nothing")
    args = parser.parse_args(argv)
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=60, follow_redirects=True) as client:
        rows = fetch(client)
    federal = sum(r["level"] == "federal" for r in rows)
    logger.info("confirmed {} of {} federal programs and {} state centers", federal, len(FEDERAL), len(rows) - federal)
    if args.dry_run or not rows:
        return 0 if rows else 1
    with get_engine().begin() as cx:
        for stmt in _DDL:
            cx.execute(text(stmt))
        cx.execute(_UPSERT, rows)
    logger.success("Saved {} programs", len(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
