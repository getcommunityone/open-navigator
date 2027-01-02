"""The dated record of each council, and the nightly list of pages to read (#6065). Every name and address is made up."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, date, datetime

import httpx
import pytest
from scrapers.officials import archive_history as ah
from scrapers.officials import crawl, history
from scrapers.officials.read_pages import page_people
from scrapers.officials.roster import governing_body_members
from scrapers.platforms.http import PoliteClient

URL = "https://sampleton.example/council"
NOW = datetime(2027, 1, 1, 9, tzinfo=UTC)
OLD, NEW = "20240402101500", "20250622101500"


def council(*names: str) -> str:
    seats = "".join(f"<div><h3>{name}</h3><p>Council Member, District {i}</p></div>" for i, name in enumerate(names, 1))
    return f"<html><head><title>City Council | Sampleton</title></head><body><h1>City Council</h1>{seats}</body></html>"


BEFORE = council("Ann Leeds", "Tom Woods", "Kyle Reedy")
AFTER = council("Ann Leeds", "Rosa Dale", "Kyle Reedy")


class Cursor:
    def __init__(self):
        self.calls = []

    def execute(self, sql, params=None):
        self.calls.append((sql, params))


def test_every_member_of_a_read_is_kept_under_its_day():
    rows = history.sightings(page_people(BEFORE, URL, "sampleton_0100001", NOW), history.WEBSITE)
    assert {r["full_name"] for r in rows} == {"Ann Leeds", "Tom Woods", "Kyle Reedy"}
    assert {(r["seen_on"], r["source_kind"], r["source_url"]) for r in rows} == {(date(2027, 1, 1), "website", URL)}


def test_a_person_who_is_not_on_the_roster_is_not_kept():
    staff = {"extractor": "rules:contact", "full_name": "Sam Clerk", "fetched_at": NOW, "title": "Clerk",
             "jurisdiction_id": "sampleton_0100001", "source_url": URL}
    assert history.sightings([staff], history.WEBSITE) == []


def test_history_is_only_ever_added_to():
    cur = Cursor()
    history.insert_sightings(cur, history.sightings(page_people(BEFORE, URL, "sampleton_0100001", NOW), history.WEBSITE))
    assert len(cur.calls) == 3
    assert all("ON CONFLICT DO NOTHING" in sql and "UPDATE" not in sql and "DELETE" not in sql for sql, _ in cur.calls)


@pytest.mark.parametrize(("body", "want"), [
    ("", []), ("[]", []),
    ('[["timestamp","digest"],["20240402101500","AAA"],["bad","BBB"]]', [("20240402101500", "AAA")]),
])
def test_the_list_of_copies(body, want):
    assert ah.listed_copies(body) == want


def _archive(copies: dict[str, tuple[str, str]], status: int = 200, refused_copy: tuple[str, int] | None = None):
    asked: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        url = str(request.url)
        asked.append(url)
        if status != 200:
            return httpx.Response(status)
        if "/cdx/" in url:
            return httpx.Response(200, text=json.dumps([["timestamp", "digest"], *([s, d] for s, (d, _) in copies.items())]))
        stamp = url.split("/web/")[1][:14]
        if refused_copy and stamp == refused_copy[0]:
            return httpx.Response(refused_copy[1])
        return httpx.Response(200, text=copies[stamp][1], headers={"content-type": "text/html"})

    saved: list[ah.PageHistory] = []

    async def go():
        http = httpx.AsyncClient(transport=httpx.MockTransport(answer), follow_redirects=True)
        client = PoliteClient(http, min_interval_s=0.0, use_vpn_bypass=False)
        pages = [ah.Page("sampleton_0100001", URL), ah.Page("otherton_0100002", URL + "2")]
        return await ah.run(pages, on_history=saved.append, client=client)

    return asyncio.run(go()), saved, asked


def test_each_copy_is_kept_under_the_copys_own_date():
    result, saved, _ = _archive({OLD: ("A", BEFORE), NEW: ("B", AFTER)})
    assert result == {"pages": 2, "done": 2, "left": 0, "refused": False}
    first = saved[0]
    days = {d: {r["full_name"] for r in first.rows if r["seen_on"] == d} for d in {r["seen_on"] for r in first.rows}}
    assert days == {date(2024, 4, 2): {"Ann Leeds", "Tom Woods", "Kyle Reedy"},
                    date(2025, 6, 22): {"Ann Leeds", "Rosa Dale", "Kyle Reedy"}}
    assert {r["source_kind"] for r in first.rows} == {"archive.org"}
    assert all(r["source_url"].startswith("https://web.archive.org/web/20") and "id_" not in r["source_url"] for r in first.rows)


def test_an_unchanged_copy_is_fetched_once_but_counts_on_both_days():
    _, saved, asked = _archive({OLD: ("A", BEFORE), NEW: ("A", BEFORE)})
    assert len({r["seen_on"] for r in saved[0].rows}) == 2
    assert sum(OLD in u or NEW in u for u in asked) == 2  # one copy for each of the two pages


@pytest.mark.parametrize("status", [403, 429])
def test_a_refusal_from_archive_org_ends_the_run(status):
    result, saved, asked = _archive({OLD: ("A", BEFORE)}, status=status)
    assert result["refused"] and result["done"] == 0 and saved == []
    assert len({u for u in asked}) == 1  # the second page is never asked for


def test_a_page_with_a_refused_copy_is_written_down_so_the_next_run_starts_behind_it():
    result, saved, asked = _archive({OLD: ("A", BEFORE), NEW: ("B", BEFORE)}, refused_copy=(NEW, 403))
    assert result == {"pages": 2, "done": 1, "left": 1, "refused": True}
    assert [h.page.jurisdiction_id for h in saved] == ["sampleton_0100001"]
    assert saved[0].refused and saved[0].copies_read == 1 and {r["seen_on"] for r in saved[0].rows} == {date(2024, 4, 2)}
    assert sum(NEW in u for u in asked) == 1 and not any(URL + "2" in u for u in asked)  # it stops, and asks nothing again


def test_too_many_requests_is_about_us_so_the_page_stays_on_the_list():
    result, saved, _ = _archive({OLD: ("A", BEFORE), NEW: ("B", BEFORE)}, refused_copy=(NEW, 429))
    assert result["refused"] and result["done"] == 0 and saved == []


def test_the_nightly_list_puts_recorded_councils_first_and_waits_7_30_or_90_days():
    sql = " ".join(crawl.DUE_SQL.split())
    assert "THEN 7 WHEN" in sql and "THEN 30 ELSE 90 END" in sql
    assert "ORDER BY p.is_recorded DESC, p.has_council DESC" in sql
    args = crawl.build_parser().parse_args(["--due", "--max-minutes", "35", "--summary-file", "x.json", "--apply"])
    assert args.due and args.max_minutes == 35 and args.apply


def test_no_new_place_is_started_after_the_time_is_up():
    places = [crawl.Place(f"t_{i}", "T", "AL", URL, []) for i in range(3)]

    async def go():
        http = httpx.AsyncClient(transport=httpx.MockTransport(lambda _r: pytest.fail("a place was read")))
        return await crawl.run(places, concurrency=2, on_result=lambda _r: None, max_minutes=1e-9,
                               client=PoliteClient(http, min_interval_s=0.0, use_vpn_bypass=False))

    assert sum(asyncio.run(go()).values()) == 0


def test_a_utility_board_is_not_the_council():
    page = council("Ann Leeds", "Tom Woods", "Kyle Reedy").replace("City Council", "Water Authority Board")
    assert governing_body_members(BEFORE) and not governing_body_members(page)


@pytest.mark.parametrize("more", ["More Info", "Learn More"])
def test_a_title_in_front_of_the_name_keeps_the_seat_below_it_and_a_link_is_not_a_person(more):
    seats = "".join(f"<div>Councilor {n}</div><div>District {i}</div><div>{more}</div>"
                    for i, n in enumerate(("Ann Leeds", "Tom Woods", "Kyle Reedy"), 1))
    page = f"<html><body><h1>City Council</h1>{seats}</body></html>"
    rows = page_people(page, URL, "sampleton_0100001", NOW)
    assert {r["full_name"]: r["title"] for r in rows} == {
        "Ann Leeds": "Councilor, District 1", "Tom Woods": "Councilor, District 2", "Kyle Reedy": "Councilor, District 3"}
