"""Agenda links on outside sites we have no reader for are kept and counted (#4371). Offline."""

from __future__ import annotations

import pytest
from scrapers.discovery import document_hosts as dh
from scrapers.discovery import page_links as pl

SITE = "https://www.examplecounty.com/"
AGENDAS = "https://www.examplecounty.com/commission-agenda-minutes/"


def _kinds(html: str, page: str) -> dict[str, str]:
    return {lk.url: lk.kind for lk in pl.extract_page_links(html, page, SITE)}


@pytest.mark.parametrize("url,text,page", [
    ("https://public.powerdms.com/ExampleAL/tree", "Agendas and Minutes", SITE),
    ("https://public.powerdms.com/ExampleAL/tree", "Click here", AGENDAS),  # the page says what it is
    ("https://drive.google.com/drive/folders/abc", "Meeting Minutes 2026", SITE),
    ("https://cap.gmdsolutions.com/connect.aspx?c=44", "Agendas/Minutes", SITE),
    ("https://example.squarespace.com/minutes", "Read more", SITE),
    ("https://files.example-cdn.net/a/b.pdf", "November 10 Meeting Packet", SITE),
    ("https://files.example-cdn.net/wp-content/uploads/2026/11/packet.pdf", "November 10 Meeting Packet", SITE),
])
def test_outside_agenda_links_are_kept(url, text, page):
    assert _kinds(f'<a href="{url}">{text}</a>', page) == {url: "meeting_documents"}


@pytest.mark.parametrize("url,text,page", [
    ("https://public.powerdms.com/ExamplePD/documents/12", "Use of Force Policy", SITE),  # a policy, not a meeting
    ("https://www.examplecounty.com/files/minutes.pdf", "Minutes", SITE),  # the government's own site
    ("https://example.legistar.com/Calendar.aspx", "Agendas and Minutes", SITE),  # a platform we already know
    ("https://www.facebook.com/sharer/sharer.php?u=https://x.org/agendas", "Facebook", AGENDAS),
    ("https://www.reddit.com/submit?url=https://x.org/minutes", "Reddit", AGENDAS),
    ("https://cms5.revize.com/revize/security/index.jsp?filename=/agendas", "Minutes Login", AGENDAS),
    ("https://www.google.com/calendar/render?text=agenda", "Add agenda to Google Calendar", AGENDAS),
    ("https://www.co.example.il.us/archive-of-meeting-minutes", "Meeting Minutes", SITE),  # its second address
    ("https://visitexample.com/trails", "A trail 10 minutes from town", SITE),
    ("https://vendor-ads.com/", "Click here", AGENDAS),
    ("https://www.al.com/news/2026/03/commission-approves-budget.html", "Commission agenda: what to know", SITE),
    ("https://localpaper.com/2026/03/council-minutes-show-split-vote.html", "Council minutes show split vote", SITE),
    ("https://example-cdn.net/es?lang=es", "Agenda en español", SITE),
    ("https://example-cdn.net/agenda.jpg", "Agenda", SITE),
    ("https://docs.google.com/forms/d/x", "Click here", AGENDAS),
    ("https://www.dropbox.com/s/x/request.pdf", "Public Records Request Form", AGENDAS),
])
def test_other_outside_links_are_not(url, text, page):
    assert "meeting_documents" not in _kinds(f'<a href="{url}">{text}</a>', page).values()


def test_the_kind_check_covers_the_new_kind():
    from scrapers.discovery import survey_meeting_sources as sms

    assert "'meeting_documents'" in sms.link_kind_check()


@pytest.mark.parametrize("url,host", [
    ("https://public.powerdms.com/ExampleAL/tree", "powerdms.com"),
    ("https://www.dropbox.com/sh/x", "dropbox.com"),
    ("https://drive.google.com/x", "drive.google.com"),
    ("https://bucket.s3.amazonaws.com/a.pdf", "s3.amazonaws.com"),
])
def test_vendor_host(url, host):
    assert dh.vendor_host(url) == host


def test_count_hosts_counts_a_government_once_and_sorts_by_use():
    rows = [
        {"jurisdiction_id": "a_01001", "jurisdiction_type": "county", "state_code": "AL", "url": "https://public.powerdms.com/A/1"},
        {"jurisdiction_id": "a_01001", "jurisdiction_type": "county", "state_code": "AL", "url": "https://public.powerdms.com/A/2"},
        {"jurisdiction_id": "b_5500100", "jurisdiction_type": "municipality", "state_code": "WI", "url": "https://public.powerdms.com/B/1"},
        {"jurisdiction_id": "c_01003", "jurisdiction_type": "county", "state_code": "AL", "url": "https://www.dropbox.com/sh/c"},
    ]
    first, second = dh.count_hosts(rows)
    assert first.row() == {"host": "powerdms.com", "governments": 2, "counties": 1, "states": 2,
                           "example_url": "https://public.powerdms.com/A/1"}
    assert second.row()["host"] == "dropbox.com"


def test_no_links_gives_an_empty_report():
    assert dh.count_hosts([]) == []


def test_reread_selects_only_sites_that_answered_and_gave_nothing():
    from scrapers.discovery import survey_meeting_sources as sms

    sql, params = sms.selection_sql(["county"], [], resurvey=False, reread_none_before="2026-12-17")
    assert "m.platform = 'none'" in sql and "m.website_status = 'ok'" in sql and "m.surveyed_at < %s::date" in sql
    assert "NOT EXISTS" not in sql and params == [["county"], "2026-12-17"]


def test_reread_keeps_the_earlier_result_when_a_site_fails_this_time(monkeypatch, tmp_path):
    import asyncio

    from scrapers.discovery import survey_meeting_sources as sms

    rows = [
        {"jurisdiction_id": i, "geoid": i, "name": i, "jurisdiction_type": "county", "state_code": "AL", "state": "Alabama"}
        for i in ("good_01001", "down_01003")
    ]
    saved: list[str] = []

    class Wh:
        def governments_with_websites(self, types, states, resurvey, limit=0, retry_failed=False, reread_none_before=None):
            assert reread_none_before == "2026-12-17"
            return rows

        def websites(self, jurisdiction_id):
            return []

        def record_history(self, results):
            pass

        def write_rows(self, rows, link_rows=()):
            saved.extend(r["jurisdiction_id"] for r in rows)
            return len(rows)

    async def survey(gov, websites, fetcher, max_pages):
        status = "ok" if gov.jurisdiction_id.startswith("good") else "unreachable"
        return sms.GovernmentResult(gov, "https://x.org/", status, None, 1, [])

    monkeypatch.setattr(sms, "survey_government", survey)
    args = sms.build_parser().parse_args(
        ["--types", "county", "--reread-none-before", "2026-12-17", "--apply", "--no-browser", "--report-dir", str(tmp_path)])
    asyncio.run(sms.run(args, Wh()))
    assert saved == ["good_01001"]


@pytest.mark.parametrize("argv", [
    ["--jurisdiction-id", "a_01001", "--reread-none-before", "2026-12-17"],
    ["--types", "county", "--reread-none-before", "yesterday"],
])
def test_reread_needs_types_and_a_real_date(argv):
    from scrapers.discovery import survey_meeting_sources as sms

    with pytest.raises(SystemExit):
        sms.main(argv)


def test_load_links_asks_for_the_kind_first(monkeypatch):
    import psycopg2

    seen = {}

    class Cur:
        description = (("jurisdiction_id",), ("jurisdiction_type",), ("state_code",), ("url",))

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, sql, params):
            seen["sql"], seen["params"] = sql, params

        def fetchall(self):
            return [("a_01001", "county", "AL", "https://www.a.gov/agendas"), ("a_01001", "county", "AL", "https://www.a.gov/m")]

    class Conn:
        def set_session(self, **kw):
            pass

        def cursor(self):
            return Cur()

        def close(self):
            pass

    monkeypatch.setattr(psycopg2, "connect", lambda dsn: Conn())
    assert dh.count_own_pages(["county"], ["al"], dsn="x") == 1
    assert "kind = %s" in seen["sql"] and seen["params"] == ["agenda_page", ["county"], ["AL"]]
