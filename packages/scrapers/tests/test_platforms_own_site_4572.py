"""The own-agendas-page reader: dated agenda and minutes files become meetings (#4572). Offline."""

from __future__ import annotations

import asyncio
import random
from datetime import date
from types import SimpleNamespace

from scrapers.discovery.page_links import agenda_page, extract_page_links
from scrapers.platforms import doctext, own_site
from scrapers.platforms.own_site import (
    Government,
    Paper,
    body_from_text,
    meetings_from_papers,
    papers_from_page,
)

PAGE = "https://www.exampletown.gov/agendas"
TODAY = date(2026, 12, 18)

HTML = """
<html><head><title>Agendas and Minutes | Example Town</title></head><body>
<h1>City Council Agendas</h1>
<nav><a href="/agendas">Agendas</a> <a href="/minutes">Minutes</a> <a href="/calendar">Calendar</a>
 <a href="/news/2026/city-council-agenda-posted">Council agenda posted</a></nav>
<ul>
 <li><a href="/files/CC_Agenda_12-02-2026.pdf">City Council Agenda December 2, 2026</a></li>
 <li><a href="/files/CC_Minutes_12-02-2026.pdf">City Council Minutes 12/2/2026</a></li>
 <li><a href="/files/Agenda_Amended_12022026.pdf">City Council Amended Agenda 12/2/2026</a></li>
 <li><a href="/files/pc_agenda_01062027.pdf">Planning Commission Agenda 01/06/2027</a></li>
 <li><a href="/files/Agenda_11-04-2024.pdf">Council Agenda 11/04/2024</a></li>
 <li><a href="/forms/agenda-request-form.pdf">Agenda request form 12/01/2026</a></li>
 <li><a href="/files/agenda-template-2026.pdf">Agenda template 2026</a></li>
 <li><a href="/staff">Call us within 10 minutes 12/03/2026</a></li>
 <li><a href="https://example.legistar.com/Calendar.aspx">Meeting calendar 12/02/2026</a></li>
 <li><a href="/files/Minutes_01-07-2026_to_02-04-2026.pdf">Minutes 1/7/2026 to 2/4/2026</a></li>
 <li><a href="/files/council-packet.pdf">Council packet</a></li>
</ul></body></html>
"""


def _papers() -> list[Paper]:
    return papers_from_page(HTML, PAGE)


def test_dated_agenda_and_minutes_files_are_listed_and_the_rest_left_out():
    urls = {p.url.rsplit("/", 1)[-1] for p in _papers()}
    assert urls == {
        "CC_Agenda_12-02-2026.pdf", "CC_Minutes_12-02-2026.pdf", "Agenda_Amended_12022026.pdf",
        "pc_agenda_01062027.pdf", "Agenda_11-04-2024.pdf",
    }
    # menu links, a form, a template, a calendar, minutes-as-time, a date range and an undated packet are all absent


def test_the_agenda_and_minutes_of_one_body_and_date_are_one_meeting():
    ms = meetings_from_papers(_papers(), portal=PAGE, jurisdiction_id="example_1", state_code="AL", since=date(2025, 12, 18), today=TODAY)
    first = next(m for m in ms if m.meeting_uid == "exampletown.gov:example_1:2026-12-02:city-council")
    assert first.agenda_url.endswith("CC_Agenda_12-02-2026.pdf") and first.minutes_url.endswith("CC_Minutes_12-02-2026.pdf")
    assert first.platform == "own_website" and first.portal == PAGE and first.detail_url == PAGE
    assert first.body_name == "City Council" and first.transcription_status == "no_video"


def test_a_second_paper_of_the_same_kind_the_same_day_gets_a_suffix():
    ms = meetings_from_papers(_papers(), portal=PAGE, since=date(2025, 12, 18), today=TODAY)
    uids = {m.meeting_uid: m for m in ms}
    second = uids["exampletown.gov:2026-12-02:city-council:2"]
    assert second.agenda_url.endswith("Agenda_Amended_12022026.pdf") and second.minutes_url is None


def test_files_older_than_since_are_left_out_and_future_ones_are_upcoming():
    ms = meetings_from_papers(_papers(), portal=PAGE, since=date(2025, 12, 18), today=TODAY)
    assert all(m.meeting_date >= date(2025, 12, 18) for m in ms)  # the 2024 agenda is gone
    upcoming = [m for m in ms if m.meeting_date >= TODAY]
    assert [m.meeting_uid for m in upcoming] == ["exampletown.gov:2027-01-06:planning-commission"]


def test_uids_do_not_depend_on_the_order_of_the_links():
    papers = _papers()
    expected = [(m.meeting_uid, m.agenda_url, m.minutes_url)
                for m in meetings_from_papers(papers, portal=PAGE, since=date(2025, 1, 1), today=TODAY)]
    for seed in range(5):
        shuffled = papers[:]
        random.Random(seed).shuffle(shuffled)
        got = [(m.meeting_uid, m.agenda_url, m.minutes_url)
               for m in meetings_from_papers(shuffled + shuffled[:2], portal=PAGE, since=date(2025, 1, 1), today=TODAY)]
        assert got == expected  # and a file listed twice is one paper


def test_a_far_future_date_is_a_misread():
    p = Paper("https://x.gov/a.pdf", "Agenda 12/02/2031", "agenda", date(2031, 12, 2), "https://x.gov/agendas")
    assert meetings_from_papers([p], portal="https://x.gov/agendas", today=TODAY) == []


def test_body_names_from_titles_and_file_names():
    assert body_from_text("City Council Regular Meeting Agenda 12/2/26") == "City Council"
    assert body_from_text("Planning_Commission_Minutes_2026-01-06.pdf") == "Planning Commission"
    assert body_from_text("Board of Commissioners Minutes") == "Board Of Commissioners"
    assert body_from_text("Agenda 12-02-2026") is None


def test_a_file_with_no_body_takes_the_page_heading_and_never_another_papers_body():
    html = ('<h1>Planning Commission</h1><a href="/m/12-02-2026.pdf">Minutes</a>'
            '<a href="/m/agenda_12-02-2026.pdf">Agenda</a><a href="/m/agenda_01-06-2027.pdf">Agenda</a>')
    ms = meetings_from_papers(papers_from_page(html, "https://x.gov/minutes"), portal="https://x.gov/minutes", today=TODAY)
    assert {m.body_name for m in ms} == {"Planning Commission"}
    day = [Paper("https://x.gov/a.pdf", "Agenda 12/2/2026", "agenda", date(2026, 12, 2), "https://x.gov/agendas", "City Council"),
           Paper("https://x.gov/m.pdf", "Minutes 12/2/2026", "minutes", date(2026, 12, 2), "https://x.gov/agendas")]
    ms = meetings_from_papers(day, portal="https://x.gov/agendas", today=TODAY)
    # Borrowing the day's one body would change the minutes' id once a second body posts (#4587 review).
    assert sorted((m.body_name or "", bool(m.agenda_url), bool(m.minutes_url)) for m in ms) == [
        ("", False, True), ("City Council", True, False)]


def test_the_reader_keeps_the_rule_the_survey_used_to_save_the_page():
    nodes = [(p.url, p.text) for p in _papers()]
    assert agenda_page(nodes, PAGE, PAGE) is not None
    assert any(link.kind == "agenda_page" for link in extract_page_links(HTML, PAGE, PAGE))


def test_own_website_is_a_platform_the_text_reader_pulls():
    assert "own_website" in doctext.PLATFORMS


class _Fetcher:
    def __init__(self, pages):
        self.pages, self.asked = pages, []

    async def fetch(self, url):
        self.asked.append(url)
        outcome, reason, html = self.pages[url]
        return SimpleNamespace(url=url, final_url=url, status_code=200, html=html, outcome=outcome, reason=reason)


def test_two_pages_of_one_host_make_one_meeting_and_a_blocked_host_is_not_asked_again():
    gov = Government("example_1", "AL", "municipality", 1000,
                     ["https://x.gov/agendas", "https://x.gov/minutes", "https://y.gov/agendas", "https://y.gov/more"])
    fetcher = _Fetcher({
        "https://x.gov/agendas": ("ok", None, '<a href="/a/agenda_12-02-2026.pdf">City Council Agenda 12/2/2026</a>'),
        "https://x.gov/minutes": ("ok", None, '<a href="/m/minutes_12-02-2026.pdf">City Council Minutes 12/2/2026</a>'),
        "https://y.gov/agendas": ("blocked", "http_403", ""),
        "https://y.gov/more": ("ok", None, ""),
    })
    stopped: dict[str, str] = {}
    results, reads = asyncio.run(own_site.read_government(fetcher, gov, since=None, stopped=stopped, today=TODAY))
    by_host = {own_site.host_of(r.portal): r for r in results}
    (m,) = by_host["x.gov"].meetings
    assert m.agenda_url and m.minutes_url and by_host["x.gov"].status == "ok"
    assert by_host["y.gov"].status == "blocked" and stopped == {"y.gov": "http_403"}
    assert "https://y.gov/more" not in fetcher.asked
    assert sum(r.outcome == "ok" for r in reads) == 2


def test_a_paper_with_no_body_keeps_its_own_id_when_a_named_paper_appears_later():
    plain = Paper("https://x.gov/a.pdf", "Agenda 12/02/2026", "agenda", date(2026, 12, 2), "https://x.gov/agendas")
    named = Paper("https://x.gov/m.pdf", "Council Minutes 12/02/2026", "minutes", date(2026, 12, 2), "https://x.gov/agendas",
                  "Council")
    alone = meetings_from_papers([plain], portal="https://x.gov/agendas", jurisdiction_id="x_1", today=TODAY)
    both = meetings_from_papers([plain, named], portal="https://x.gov/agendas", jurisdiction_id="x_1", today=TODAY)
    assert [m.meeting_uid for m in alone] == ["x.gov:x_1:2026-12-02:meeting"]
    assert "x.gov:x_1:2026-12-02:meeting" in {m.meeting_uid for m in both}


def test_two_governments_on_one_host_get_different_ids():
    p = Paper("https://county.gov/a.pdf", "Agenda 12/02/2026", "agenda", date(2026, 12, 2), "https://county.gov/towns")
    a = meetings_from_papers([p], portal="https://county.gov/towns", jurisdiction_id="town_a", today=TODAY)
    b = meetings_from_papers([p], portal="https://county.gov/towns", jurisdiction_id="town_b", today=TODAY)
    assert a[0].meeting_uid != b[0].meeting_uid


def test_a_stopped_host_is_not_asked_again_by_a_government_waiting_on_it():
    import asyncio

    from scrapers.platforms.own_site import Government, read_government

    calls = []

    class Page:
        def __init__(self, outcome):
            self.outcome, self.reason, self.html, self.final_url = outcome, "403" if outcome == "blocked" else None, "", None

    class F:
        async def fetch(self, url):
            calls.append(url)
            await asyncio.sleep(0)
            return Page("blocked")

    async def go():
        stopped, locks = {}, {}
        g1 = Government("a_1", "AL", "municipality", 1, ["https://shared.gov/a"])
        g2 = Government("b_1", "AL", "municipality", 1, ["https://shared.gov/b"])
        await asyncio.gather(
            read_government(F(), g1, since=None, stopped=stopped, today=TODAY, host_locks=locks),
            read_government(F(), g2, since=None, stopped=stopped, today=TODAY, host_locks=locks),
        )

    asyncio.run(go())
    assert len(calls) == 1
