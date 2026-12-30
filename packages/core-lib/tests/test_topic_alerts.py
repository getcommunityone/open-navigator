"""#3578: topic alert lines and emails (core_lib.notify.topic_alerts, alert_render, the weekly email's topics). Offline."""

from __future__ import annotations

import asyncio
from datetime import date

import pytest
from core_lib.email import EmailSettings, FakeTransport, read_token, send
from core_lib.notify import alerts
from core_lib.notify.alert_render import (
    MAX_ITEMS,
    build_daily_alert_email,
    daily_subject,
)
from core_lib.notify.editions import PlaceWeek
from core_lib.notify.topic_alerts import (
    ALERT_BASES,
    AlertItem,
    TopicAlerts,
    alert_item,
    assemble,
    load_details,
    topic_name,
)
from core_lib.notify.weekly_render import build_weekly_email
from core_lib.privacy.served import build_official_index

SECRET = "test-secret-" + "z" * 40
SITE = "https://site.example.test"
WEEK = date(2026, 12, 7)
DAY = date(2026, 12, 14)
SETTINGS = EmailSettings(
    transport="fake",
    postal_address="1 Test Street, Testville, AL 00000",
    token_secret=SECRET,
    public_site_url=SITE,
)


def _row(**over):
    row = {
        "topic_upcoming_id": "u1",
        "topic_slug": "data-centers",
        "kind": "meeting",
        "item_date": date(2026, 12, 16),
        "item_time": "6:00 PM",
        "jurisdiction_id": "test_place_a",
        "jurisdiction_name": "Testville",
        "state_code": "AL",
        "body_name": "Test City Council",
        "title": "Regular meeting",
        "source_url": "https://agenda.example.test/1",
        "source_label": "Agenda",
        "tentative": False,
    }
    row.update(over)
    return row


def _item(n: int) -> AlertItem:
    return AlertItem(
        match_id=n,
        topic_upcoming_id=f"u{n}",
        item_date=date(2026, 12, 16 + n % 5),
        title=f"Meeting {n}",
        url=f"https://agenda.example.test/{n}",
        where="Testville, AL",
    )


def test_only_confirmed_bases_alert() -> None:
    assert ALERT_BASES == ("agenda_text", "official_notice")


def test_an_alert_line_is_copied_from_the_row() -> None:
    item = alert_item(7, _row())
    assert item is not None
    assert (item.title, item.where, item.body, item.time, item.url) == (
        "Regular meeting",
        "Testville, AL",
        "Test City Council",
        "6:00 PM",
        "https://agenda.example.test/1",
    )
    # No title: the board names it, and isn't repeated.
    no_title = alert_item(7, _row(title=None))
    assert no_title is not None and (no_title.title, no_title.body) == (
        "Test City Council",
        None,
    )
    # No government name on the row and none found: the state code alone, never a made-up name.
    assert alert_item(7, _row(jurisdiction_name=None)).where == "AL"
    # Neither: what the link is.
    assert alert_item(7, _row(title=" ", body_name=None)).title == "Agenda"


@pytest.mark.parametrize(
    "url",
    ["javascript:alert(1)", "ftp://x.example.test", 'https://x.example.test/"><b>', ""],
)
def test_an_item_without_a_web_link_is_left_out(url: str) -> None:
    assert alert_item(1, _row(source_url=url)) is None


def test_assemble_groups_by_topic_and_drops_items_no_longer_served() -> None:
    details = {
        "u1": _row(),
        "u2": _row(
            topic_upcoming_id="u2", item_date=date(2026, 12, 15), title="Earlier"
        ),
    }
    topics = assemble(
        [(1, "data-centers", "u1"), (2, "data-centers", "u2"), (3, "housing", "gone")],
        details,
        {"data-centers": "Data centers"},
    )
    assert [t.name for t in topics] == ["Data centers"]
    assert [i.title for i in topics[0].items] == ["Earlier", "Regular meeting"]
    assert topics[0].match_ids == [2, 1]


def test_a_topic_without_a_catalog_name_keeps_its_slug_words() -> None:
    assert topic_name("data-centers", {}) == "Data centers"
    assert (
        topic_name("data-centers", {"data-centers": "Data  centres\n"})
        == "Data centres"
    )


def test_the_daily_email_has_a_stop_link_per_topic_and_passes_the_builder() -> None:
    topics = [
        TopicAlerts("data-centers", "Data centers", (_item(1),)),
        TopicAlerts("housing", "Housing", (_item(2), _item(3))),
    ]
    message = build_daily_alert_email(
        to="reader@example.test",
        user_id=4,
        topics=topics,
        day=DAY,
        site=SITE,
        secret=SECRET,
    )
    assert message.subject == "Coming up on your topics: 3 new items"
    assert [s.label for s in message.stop_links] == [
        "alerts for Data centers",
        "alerts for Housing",
    ]
    claims = [
        read_token(s.url.split("token=", 1)[1], secret=SECRET)
        for s in message.stop_links
    ]
    assert [(c.user_id, c.scope, c.target) for c in claims] == [
        (4, "topic", "data-centers"),
        (4, "topic", "housing"),
    ]
    assert (
        read_token(message.one_click_url.split("token=", 1)[1], secret=SECRET).scope
        == "all"
    )
    fake = FakeTransport()
    assert send(message, settings=SETTINGS, transport=fake).ok
    text = fake.sent[0].get_body(("plain",)).get_content()
    assert (
        "Stop alerts for Housing: https://site.example.test/unsubscribe?token=" in text
    )
    assert "Get these in your Monday email instead" in text


def test_daily_subjects() -> None:
    one = [TopicAlerts("data-centers", "Data centers", (_item(1),))]
    assert daily_subject(one) == "Coming up on Data centers in Testville, AL"
    with pytest.raises(ValueError):
        build_daily_alert_email(
            to="reader@example.test",
            user_id=1,
            topics=[TopicAlerts("x", "X", ())],
            day=DAY,
            site=SITE,
            secret=SECRET,
        )


def test_a_long_topic_shows_five_lines_then_and_n_more() -> None:
    topic = TopicAlerts(
        "data-centers", "Data centers", tuple(_item(n) for n in range(1, MAX_ITEMS + 3))
    )
    message = build_weekly_email(
        to="reader@example.test",
        user_id=1,
        places=[],
        week=WEEK,
        site=SITE,
        secret=SECRET,
        topics=[topic],
    )
    assert message.subject == "Your topics this week: Data centers"
    assert message.text.count("https://agenda.example.test/") == MAX_ITEMS
    assert (
        "And 2 more on Data centers: https://site.example.test/stories/data-centers"
        in message.text
    )
    assert (
        message.reason
        == "You follow Data centers on CommunityOne Navigator, with alerts in your weekly email"
    )


def test_topic_lines_are_escaped() -> None:
    item = AlertItem(
        1,
        "u1",
        date(2026, 12, 16),
        'Approve "A" & <script>',
        "https://agenda.example.test/?a=1&b=2",
        "Test <b>ville</b>",
    )
    message = build_weekly_email(
        to="reader@example.test",
        user_id=1,
        places=[PlaceWeek("p1", "Testville", meeting_count=1)],
        week=WEEK,
        site=SITE,
        secret=SECRET,
        topics=[TopicAlerts("t", "Topic <i>", (item,))],
    )
    assert (
        "<script>" not in message.html
        and "<b>ville" not in message.html
        and "<i>" not in message.html
    )
    assert "Approve &quot;A&quot; &amp; &lt;script&gt;" in message.html
    assert (
        message.reason
        == "You follow Testville and Topic <i> on CommunityOne Navigator, with email on"
    )


def test_the_summary_holds_counts_only() -> None:
    counts = alerts.AlertRunCounts(readers=2, to_send=2, items=3)
    line = counts.summary(DAY, dry_run=True)
    assert line == (
        "daily topic alerts 2026-12-14 (dry run, nothing sent or written): 2 would get an email (3 alerts); "
        "2 daily readers with something new, 0 already done"
    )


def test_the_cli_checks_its_arguments() -> None:
    with pytest.raises(SystemExit):
        alerts.main(["--only-user", "0"])
    with pytest.raises(SystemExit):
        alerts.main(["--dry-run", "--send"])
    with pytest.raises(SystemExit, match="--day"):
        alerts._parse_day("tomorrow")
    assert alerts._parse_day("2026-12-14") == DAY


# --- the privacy filter (#5551); every name and address here is made up ----------------------------------------------


class _Serving:
    """A serving database that answers the details query, and the officials when it has them."""

    def __init__(self, rows: list[dict], officials: list[dict] | None = None) -> None:
        self.rows, self.officials, self.asked = rows, officials, []

    async def fetch(self, sql: str, *_args):
        self.asked.append(sql)
        if "topic_upcoming" in sql:
            return self.rows
        if "person_government" in sql and self.officials is not None:
            return self.officials
        raise RuntimeError("not served")


def test_an_alert_title_is_filtered_and_officials_keep_their_names():
    rows = [
        _row(topic_upcoming_id="u1", title="Rental permit for Dana Quillfeather, 4127 Elmwood Drive"),
        _row(topic_upcoming_id="u2", title="Alex Thistlewood presents the budget"),
    ]
    officials = [{"state_code": "AL", "jurisdiction": "Testville", "full_name": "Alex Thistlewood", "office": "government"}]
    details = asyncio.run(load_details(_Serving(rows, officials), ["u1", "u2"]))
    assert alert_item(1, details["u1"]).title == "Rental permit for Dana Q. (address not shown)"
    assert alert_item(2, details["u2"]).title == "Alex Thistlewood presents the budget"
    without = asyncio.run(load_details(_Serving(rows), ["u1", "u2"]))
    assert alert_item(2, without["u2"]).title == "Alex T. presents the budget"


def test_the_officials_are_read_only_when_a_title_would_change():
    serving = _Serving([_row()])
    assert asyncio.run(load_details(serving, ["u1"]))["u1"]["title"] == "Regular meeting"
    assert len(serving.asked) == 1


def test_a_caller_that_holds_the_officials_doesnt_read_them_again():
    """The alert bell is opened on every page: the website's API passes the list it already holds."""
    index = build_official_index(
        [{"state_code": "AL", "jurisdiction": "Testville", "full_name": "Alex Thistlewood", "office": "government"}]
    )
    serving = _Serving([_row(title="Alex Thistlewood answers Dana Quillfeather")])
    details = asyncio.run(load_details(serving, ["u1"], index))
    assert details["u1"]["title"] == "Alex Thistlewood answers Dana Q."
    assert len(serving.asked) == 1
