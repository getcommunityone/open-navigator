"""Permits, business license, trash and short-term rental links on a government's own site (#5588). Offline."""

from __future__ import annotations

import argparse
import asyncio

import pytest
from scrapers.discovery import page_links as pl
from scrapers.discovery import survey_meeting_sources as sms

SITE = "https://www.cityofexample.gov/"


def _links(html: str, page: str = SITE) -> list[pl.PageLink]:
    return pl.extract_page_links(f"<html><body>{html}</body></html>", page, SITE)


def _best(html: str, kind: str) -> str | None:
    """The address of the first link kept for ``kind``."""
    return next((lk.url for lk in pl.select_links(_links(html)) if lk.kind == kind), None)


@pytest.mark.parametrize("path,text,kind", [
    ("/416/Building-Permits", "Building Permits", "permits"),
    ("/permits", "Permits & Inspections", "permits"),
    ("/apply", "Apply for a Permit", "permits"),
    ("/doineedapermit", "Do I Need a Permit?", "permits"),
    ("/revenue/business-licenses", "Business Licenses", "business_license"),
    ("/finance/btr", "Business Tax Receipts", "business_license"),
    ("/start", "Get a Business License", "business_license"),
    ("/garbage-trash", "Garbage & Trash", "trash"),
    ("/solid-waste", "Solid Waste & Recycling", "trash"),
    ("/pickup", "Trash Pick-Up Schedule", "trash"),
    ("/str", "Short-Term Rentals", "short_term_rental"),
    ("/str-license", "Short Term Rental License (opens in a new tab)", "short_term_rental"),
])
def test_a_general_page_is_kept(path, text, kind):
    assert kind in pl.service_kinds(SITE.rstrip("/") + path, text)


@pytest.mark.parametrize("path,text", [
    ("/raffle-permit", "Raffle Permit"),
    ("/clerk/permits", "Raffle Permit"),
    ("/special-event-permits", "Special Event Permits"),
    ("/permits/events", "Special Event Permits"),
    ("/bulky-item-pickup-permit", "Bulky Item Pickup Permit"),
    ("/burn", "Burn Permit"),
    ("/parking", "Parking Permits"),
    ("/liquor", "Liquor License"),
    ("/news/trash-schedule-change", "Trash Collection"),  # a news item, whatever its link says
    ("/CivicAlerts.aspx?AID=12", "Garbage Collection"),
    ("/2026/11/26/thanksgiving", "Thanksgiving Trash Schedule"),
    ("/thanksgiving", "Trash Pickup December 24, 2026"),
    ("/events/recycling-day", "Recycling"),
    ("/calendar/recycling", "Trash and Recycling"),
    ("/recycle", "Electronics Recycling Event"),
    ("/recycling", "Recycling"),  # recycling alone is not the trash service
    ("/es/permits", "Permits"),
    ("/permits?lang=es", "Permits"),
    ("/files/permit.pdf", "Building Permits"),
    ("/DocumentCenter/View/12/Permits", "Permits"),
    ("/pay", "Pay Business License"),
    ("/team/permits", "Permits"),
])
def test_a_special_dated_or_translated_page_is_not_kept(path, text):
    assert pl.service_kinds(SITE.rstrip("/") + path, text) == []


def test_the_general_page_wins_over_a_narrower_one():
    assert _best('<a href="/p">Residential Building Permits</a><a href="/development-services/permits">Permits</a>'
                 '<a href="/raffle">Raffle Permit</a>', "permits") == SITE + "development-services/permits"
    assert _best('<a href="/r">Yard Waste and Recycling Schedule</a><a href="/public-works/trash">Trash</a>', "trash") \
        == SITE + "public-works/trash"


@pytest.mark.parametrize("url", [
    "https://www.cityofexample.gov.permits.example.net/permits",  # the site's name inside another host
    "https://notcityofexample.gov/permits",
    "https://www.cityofexample.gov@example.net/permits",
    "https://permitportal.example.net/cityofexample",
])
def test_a_page_off_the_governments_own_site_is_not_kept(url):
    assert not [lk for lk in _links(f'<a href="{url}">Building Permits</a>') if lk.kind in pl.SERVICE_KINDS]
    assert _best('<a href="https://permits.cityofexample.gov/">Building Permits</a>', "permits")  # its own subdomain is


def test_a_kept_link_carries_the_page_it_was_on():
    page = SITE + "development-services"
    (link,) = [lk for lk in _links('<a href="/permits">Permits</a>', page) if lk.kind == "permits"]
    assert (link.url, link.link_text, link.found_on, link.same_site) == (SITE + "permits", "Permits", page, True)


@pytest.mark.parametrize("base,expected", [
    ('<base href="https://www.cityofexample.gov/">', "https://www.cityofexample.gov/government/permits.php"),
    ('<base href="/">', "https://www.cityofexample.gov/government/permits.php"),
    ("", "https://www.cityofexample.gov/government/government/permits.php"),
    ('<base href="">', "https://www.cityofexample.gov/government/government/permits.php"),
    ('<base target="_blank">', "https://www.cityofexample.gov/government/government/permits.php"),
    ('<base href="javascript:void(0)">', "https://www.cityofexample.gov/government/government/permits.php"),
])
def test_a_relative_link_starts_from_the_pages_own_base_address(base, expected):
    page = SITE + "government/agendas.php"
    html = f'<html><head>{base}</head><body><a href="government/permits.php">Permits</a></body></html>'
    assert [lk.url for lk in pl.extract_page_links(html, page, SITE) if lk.kind == "permits"] == [expected]


def test_the_kinds_we_had_do_not_change():
    """A service link is added beside what the page gave before, never instead of it."""
    before = ('<a href="/council">City Council</a><a href="/directory">Staff Directory</a><a href="/boards">Boards</a>'
              '<a href="https://library.municode.com/tx/example">Municipal Code</a>'
              '<a href="/str-rules">Short-Term Rental Ordinance</a>')
    services = '<a href="/permits">Permits</a><a href="/trash">Trash</a><a href="/business-license">Business License</a>'

    def old_kinds(html):
        return [(lk.kind, lk.url) for lk in pl.select_links(_links(html)) if lk.kind not in pl.SERVICE_KINDS]

    assert old_kinds(before + services) == old_kinds(before)
    assert {k for k, _ in old_kinds(before)} >= {"officials", "directory", "bodies", "code"}
    assert pl.classify_link(SITE + "permits", "Permits") is None  # the survey's own rule is untouched


# --- the links-only run -----------------------------------------------------------------------------------------------

GOVS = [
    {"jurisdiction_id": "big_1", "name": "Big", "state_code": "AL", "jurisdiction_type": "municipality"},
    {"jurisdiction_id": "refuses_1", "name": "Refuses", "state_code": "AL", "jurisdiction_type": "municipality"},
    {"jurisdiction_id": "down_1", "name": "Down", "state_code": "AL", "jurisdiction_type": "municipality"},
]
WEBSITES = {"big_1": "https://big.gov/", "refuses_1": "https://refuses.gov/", "down_1": "https://down.gov/"}


class _Warehouse:
    def __init__(self):
        self.asked: dict = {}
        self.saved: list = []

    def websites(self, jurisdiction_id):
        return [{"website_url": WEBSITES[jurisdiction_id], "website_source": "gsa"}]

    def governments_with_websites(self, types, states, resurvey, limit=0, **kwargs):
        self.asked = kwargs
        return GOVS

    def write_service_links(self, jurisdiction_ids, link_rows):
        self.saved.append((sorted(jurisdiction_ids), sorted((r["jurisdiction_id"], r["kind"], r["url"]) for r in link_rows)))

    def write_rows(self, *a, **k):
        raise AssertionError("a links-only run must not write meeting sources")

    record_history = write_rows


def test_a_links_only_run_reads_one_page_each_and_renews_only_the_service_links(tmp_path, monkeypatch):
    opened: list[str] = []

    async def fetch(self, url):
        opened.append(url)
        if "refuses" in url:
            return sms.Page(url=url, final_url=url, html="", status_code=403, outcome="blocked", reason="http_403")
        if "down" in url:
            return sms.Page(url=url, final_url=url, html="", status_code=0, outcome="unreachable", reason="timeout")
        html = '<a href="/permits">Permits</a><a href="/council">City Council</a><a href="/meetings">Meetings</a>'
        return sms.Page(url=url, final_url=url, html=html, status_code=200, outcome="ok", reason=None)

    monkeypatch.setattr(sms.Fetcher, "fetch", fetch)
    wh = _Warehouse()
    args = argparse.Namespace(
        data_center_sites=False, jurisdiction_id=None, types="municipality", states=None, resurvey=False, limit=0,
        batch=0, concurrency=1, timeout=1.0, no_browser=True, max_pages=10, youtube_search=0, apply=True,
        report_dir=str(tmp_path), links_only=True, skip=0,
    )
    asyncio.run(sms.run(args, wh))
    assert sorted(opened) == ["https://big.gov/", "https://down.gov/", "https://refuses.gov/"]
    assert wh.asked["links_only"] is True and wh.asked["skip"] == 0
    # the site that refused is renewed with nothing, so it keeps no service link; the one that timed out is left alone
    assert wh.saved == [(["big_1", "refuses_1"], [("big_1", "permits", "https://big.gov/permits")])]


def test_a_links_only_run_takes_the_largest_places_first_and_can_carry_on():
    sql, params = sms.selection_sql(["municipality"], [], False, limit=200, links_only=True, skip=400)
    assert "m.website_status = 'ok'" in sql and "NOT EXISTS" not in sql
    assert sql.split("ORDER BY ", 1)[1].startswith("(SELECT max(p.population)") and "DESC NULLS LAST" in sql
    assert sql.endswith("LIMIT %s OFFSET %s") and params[-2:] == [200, 400]


def test_the_normal_survey_selection_is_unchanged():
    sql, _ = sms.selection_sql(["municipality"], [], False)
    assert sql.endswith("ORDER BY j.state_code, j.jurisdiction_id") and "population" not in sql


@pytest.mark.parametrize("argv", [
    ["--links-only"],
    ["--links-only", "--types", "county", "--resurvey"],
    ["--types", "county", "--skip", "5"],
])
def test_links_only_refuses_options_that_do_not_go_with_it(argv):
    with pytest.raises(SystemExit):
        sms.main(argv)
