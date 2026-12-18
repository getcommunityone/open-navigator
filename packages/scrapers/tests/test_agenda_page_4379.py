"""The government's own agendas page is saved during the survey (#4379). Offline."""

from __future__ import annotations

import pytest
from scrapers.discovery import page_links as pl

SITE = "https://www.examplecounty.com/"
PAGE = "https://www.examplecounty.com/government/agendas-minutes"


def _page(html: str, page: str = PAGE):
    return next((lk for lk in pl.extract_page_links(html, page, SITE) if lk.kind == "agenda_page"), None)


def test_the_page_is_saved_with_its_newest_file():
    got = _page('<a href="/files/a.pdf">Minutes January 6, 2026</a><a href="/files/b.pdf">Agenda December 2, 2026</a>')
    assert got.url == got.found_on == PAGE and got.link_text == "Agenda December 2, 2026" and got.same_site


@pytest.mark.parametrize("html", [
    '<a href="/files/12022026.pdf">December 2, 2026</a>',  # the page's address says what the files are
    '<a href="/DocumentCenter/View/12/Council-Minutes">Council Minutes</a>',
    '<a href="/meetings/2026-12-02-agenda">Agenda</a>',  # a dated page, not a file
])
def test_files_and_dated_pages_count(html):
    assert _page(html) is not None


def test_any_other_page_needs_two_agenda_files():
    one = '<a href="/files/planning-agenda.pdf">Planning Agenda</a>'
    two = one + '<a href="/files/planning-minutes.pdf">Planning Minutes</a>'
    assert _page(one, SITE) is None
    assert _page(two, "https://www.examplecounty.com/planning").url == "https://www.examplecounty.com/planning"


@pytest.mark.parametrize("html,page", [
    ('<a href="/government/agendas">Agendas and Minutes</a>', SITE),  # a menu link
    ('<a href="/files/budget.pdf">2027 Budget</a>', SITE),
    ('<a href="/news/2026-12-02">December 2, 2026 agenda news</a>', SITE),
    ('<a href="https://drive.google.com/x">Agenda December 2, 2026</a>', PAGE),  # somebody else's site
    ('<a href="/trails">10 minutes away</a>', PAGE),
    ('<a href="/calendar/2026-12-02">December 2, 2026</a>', PAGE),
    ('<a href="/files/agenda-request.pdf">Agenda Request Form</a>', PAGE),
    ('<a href="/calendar/event/12">Council Meeting Dec 2, 2026 agenda</a>', PAGE),
    ('<a href="/files/agenda-template.pdf">Agenda template</a>', PAGE),
    ('<a href="/files/jobs.pdf">Agenda for Success: Jobs</a>', PAGE),
    ('<a href="/files/minutes-away.pdf">Five minutes away</a>', SITE),
])
def test_other_pages_do_not(html, page):
    assert _page(html, page) is None
