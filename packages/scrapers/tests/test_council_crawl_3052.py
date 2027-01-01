"""The job that reads council pages (#3052): which pages it asks for, when it stops, and what it saves. No network, no DB."""

from __future__ import annotations

import asyncio
import re
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from scrapers.officials import crawl, history
from scrapers.officials import read_pages as rp
from scrapers.platforms.http import Blocked, RobotsDisallowed

HOME = "https://www.sampleton.org/"
NOW = datetime(2026, 12, 30, tzinfo=UTC)
COUNCIL = (
    "<html><head><title>City Council</title></head><body><main><h1>City Council</h1><p>Ann Leeds, Mayor</p>"
    "<p>Tom Reedy, Council Member</p><p>Cal Woods, Council Member</p><p>Nan Tipton, Council Member</p></main></body></html>"
)


class Site:
    """Answers each URL from a dict; an exception is raised, anything missing is a page that names nobody."""

    def __init__(self, pages):
        self.pages, self.asked = pages, []

    async def get(self, url, **_):
        self.asked.append(url)
        page = self.pages.get(url, "<html><body><h1>Parks</h1></body></html>")
        if isinstance(page, Exception):
            raise page
        return SimpleNamespace(text=page, url=url, headers={"content-type": "text/html"})


def _place(*links):
    return crawl.Place("sampleton_0100000", "Sampleton", "AL", HOME, list(links))


def _read(pages, *links):
    site = Site(pages)
    return asyncio.run(crawl.read_place(_place(*links), site, now=lambda: NOW)), site.asked


def test_a_saved_council_link_is_read_first_and_ends_the_visit():
    council = HOME + "council"
    result, asked = _read({council: COUNCIL}, (HOME + "library-board", "Library Board"), (council, "City Council"))
    assert asked == [council]
    assert result.outcome == "members"
    assert {p["full_name"] for p in result.people if p["extractor"] == rp.ROSTER_EXTRACTOR} >= {"Tom Reedy", "Cal Woods", "Nan Tipton"}
    # the page's members and its read carry one time, which is how staging picks the newest read
    assert {p["fetched_at"] for p in result.people} == {result.reads[-1]["fetched_at"]}


def test_without_a_saved_link_it_goes_home_then_government_then_council():
    pages = {HOME: '<a href="/government">Government</a>', HOME + "government": '<a href="/council">City Council</a>', HOME + "council": COUNCIL}
    result, asked = _read(pages)
    assert asked == [HOME, HOME + "government", HOME + "council"]
    assert result.outcome == "members"


@pytest.mark.parametrize("refusal, outcome", [(Blocked("403"), "blocked"), (RobotsDisallowed("robots"), "robots")])
def test_a_site_that_refuses_is_recorded_with_nobody(refusal, outcome):
    result, _ = _read({HOME: refusal})
    assert (result.outcome, result.people) == (outcome, [])


def test_a_refused_council_page_ends_the_visit():
    council = HOME + "council"
    result, asked = _read({council: Blocked("403")}, (council, "City Council"))
    assert asked == [council]
    assert result.outcome == "blocked"


def test_never_more_than_the_request_limit():
    pages = {HOME: "".join(f'<a href="/c{i}">City Council {i}</a>' for i in range(20))}
    _, asked = _read(pages)
    assert len(asked) <= crawl.MAX_REQUESTS


class Conn:
    def __init__(self):
        self.ran, self.commits = [], 0

    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def execute(self, sql, params=None):
        self.ran.append((sql, params))

    def commit(self):
        self.commits += 1


def test_a_place_is_saved_whole_and_nothing_is_deleted():
    council = HOME + "council"
    result, _ = _read({council: COUNCIL}, (council, "City Council"))
    conn = Conn()
    crawl.save(conn, result)
    assert conn.commits == 1
    assert len(conn.ran) == 2 * len(result.people) + len(result.reads)  # each member also goes into the history (#6065)
    assert all(sql.strip().startswith("INSERT INTO bronze.bronze_official_") for sql, _ in conn.ran)


def test_a_place_with_no_council_page_still_gets_a_row_so_it_is_not_asked_again():
    conn = Conn()
    crawl.save(conn, crawl.PlaceResult(_place()))
    [(sql, row)] = conn.ran
    assert crawl.READ_TABLE in sql and row["outcome"] == "no_page"


def test_the_dbt_macro_makes_the_same_tables():
    macro = (Path(__file__).parents[3] / "dbt_project/macros/ensure_official_page_tables.sql").read_text()

    def columns(sql: str) -> list[str]:
        body = re.search(r"\((.*)\)", sql, re.DOTALL).group(1)
        return [" ".join(line.lower().split()).rstrip(",") for line in body.strip().splitlines()]

    made = re.findall(r"create table if not exists \S+ \(.*?\n\)", macro, re.DOTALL)
    assert [columns(m) for m in made] == [columns(rp.CREATE_TABLE_SQL), columns(crawl.CREATE_READ_SQL),
                                         columns(history.CREATE_SIGHTING_SQL)]
