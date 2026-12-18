"""#3577: the weekly place paper email's layout, text and CLI, offline (no database, no network).

The job against Postgres (claims, retries, pacing, quiet weeks) is tests/db/test_weekly_email_db.py.
"""

from __future__ import annotations

from datetime import date

import pytest
from core_lib.email import EmailSettings, FakeTransport, read_token, send
from core_lib.notify import weekly_email
from core_lib.notify.editions import Line, PlaceWeek, line_url, place_weeks
from core_lib.notify.weekly_email import Pace, RunCounts, last_full_week
from core_lib.notify.weekly_render import (
    MAX_PLACES,
    build_weekly_email,
    layout,
    week_label,
)

WEEK = date(2026, 12, 7)
SECRET = "test-secret-" + "y" * 40
SITE = "https://site.example.test"
SETTINGS = EmailSettings(
    transport="fake",
    postal_address="1 Test Street, Testville, AL 00000",
    token_secret=SECRET,
)


def _news(jid: str, name: str) -> PlaceWeek:
    return PlaceWeek(
        jurisdiction_id=jid,
        name=name,
        meeting_count=1,
        decisions=(
            Line(title=f"{name} decides", url=f"https://video.example.test/{jid}"),
        ),
    )


def _quiet(jid: str, name: str) -> PlaceWeek:
    return PlaceWeek(jurisdiction_id=jid, name=name)


def test_week_labels_match_the_web() -> None:
    assert week_label(date(2026, 12, 7)) == "7–13 December 2026"
    assert week_label(date(2026, 11, 30)) == "30 November – 6 December 2026"
    assert week_label(date(2026, 12, 28)) == "28 December 2026 – 3 January 2027"


def test_headline_is_the_top_decision_else_the_plain_count() -> None:
    assert _news("p1", "Testville").headline == "Testville decides"
    assert PlaceWeek("p2", "Two", meeting_count=2).headline == "2 meetings recorded"
    assert PlaceWeek("p3", "One", meeting_count=1).headline == "1 meeting recorded"
    assert not PlaceWeek("p4", "Quiet").has_news
    upcoming = PlaceWeek(
        "p5", "Soon", coming_up=(Line("Hearing", "https://agenda.example.test/1"),)
    )
    assert upcoming.has_news and upcoming.headline == "No meetings recorded this week"


def test_line_urls_are_web_links_only_with_the_youtube_moment() -> None:
    assert (
        line_url("https://www.youtube.com/watch?v=abc", 42)
        == "https://www.youtube.com/watch?v=abc&t=42"
    )
    assert line_url("https://youtu.be/abc", 7) == "https://youtu.be/abc?t=7"
    assert (
        line_url("https://video.example.test/x", 42) == "https://video.example.test/x"
    )
    assert (
        line_url("https://www.youtube.com/watch?v=abc", None)
        == "https://www.youtube.com/watch?v=abc"
    )
    for bad in (
        "javascript:alert(1)",
        "mailto:x",
        "",
        None,
        "https://x.example.test/a b",
    ):
        assert line_url(bad, None) is None


def test_place_weeks_keep_three_lines_and_only_future_coming_up() -> None:
    edition = {
        "jurisdiction_id": "p1",
        "display_name": "Testville, AL",
        "edition_kind": "county_rollup",
        "meeting_count": 3,
        "decision_count": 5,
    }
    lines = [
        {
            "jurisdiction_id": "p1",
            "section": "decisions",
            "rank_in_section": r,
            "title": f"Decision {r}",
            "source_url": f"https://video.example.test/{r}",
            "start_seconds": None,
            "occurred_on": WEEK,
            "from_name": "Northport, Alabama",
        }
        for r in (4, 1, 3, 2)
    ] + [
        {
            "jurisdiction_id": "p1",
            "section": "next_week",
            "rank_in_section": 1,
            "title": "Past",
            "source_url": "https://agenda.example.test/1",
            "start_seconds": None,
            "occurred_on": date(2026, 12, 10),
            "from_name": None,
        },
        {
            "jurisdiction_id": "p1",
            "section": "next_week",
            "rank_in_section": 2,
            "title": "Undated",
            "source_url": "https://agenda.example.test/2",
            "start_seconds": None,
            "occurred_on": None,
            "from_name": None,
        },
        {
            "jurisdiction_id": "p1",
            "section": "next_week",
            "rank_in_section": 3,
            "title": "Ahead",
            "source_url": "https://agenda.example.test/3",
            "start_seconds": None,
            "occurred_on": date(2026, 12, 16),
            "from_name": None,
        },
    ]
    weeks = place_weeks(
        [edition],
        lines,
        {"p1": "Testville, Alabama", "p2": "Quietville, Alabama", "p3": ""},
        today=date(2026, 12, 14),
    )
    p1 = weeks["p1"]
    assert [ln.title for ln in p1.decisions] == [
        "Decision 1",
        "Decision 2",
        "Decision 3",
    ]
    # A county roll-up names the government each line came from.
    assert p1.decisions[0].government == "Northport"
    assert [ln.title for ln in p1.coming_up] == ["Ahead"]
    assert p1.name == "Testville, AL"
    # No edition that week: quiet, with its name. No name at all: left out.
    assert weeks["p2"] == PlaceWeek("p2", "Quietville, Alabama")
    assert "p3" not in weeks


def test_ten_places_at_most_news_first_then_and_n_more() -> None:
    places = [_quiet(f"q{i:02}", f"Quiet {i:02}") for i in range(8)] + [
        _news(f"n{i:02}", f"News {i:02}") for i in range(4)
    ]
    lay = layout(places)
    assert [p.jurisdiction_id for p in lay.with_news] == ["n00", "n01", "n02", "n03"]
    assert len(lay.shown) == MAX_PLACES and lay.more == 2

    message = build_weekly_email(
        to="reader@example.test",
        user_id=9,
        places=places,
        week=WEEK,
        site=SITE,
        secret=SECRET,
    )
    assert (
        message.subject
        == "Our Town Weekly · News 00 and 11 more places · 7–13 December 2026"
    )
    assert (
        message.reason
        == "You follow 12 places on CommunityOne Navigator, with their weekly email on"
    )
    assert "Quiet 00: no meetings recorded this week." in message.text
    assert "Quiet 07" not in message.text  # beyond the ten
    assert (
        f"And 2 more places you follow: {SITE}/settings?section=account&tab=following"
        in message.text
    )
    assert "And 2 more places you follow" in message.html
    # One stop link per shown place, each a place token for that reader; stop-all and one-click carry the all token.
    assert len(message.stop_links) == MAX_PLACES
    claims = [
        read_token(link.url.split("token=", 1)[1], secret=SECRET)
        for link in message.stop_links
    ]
    assert {(c.user_id, c.scope) for c in claims} == {(9, "place")}
    assert (
        claims[0].target == "n00"
        and message.stop_links[0].label == "Our Town Weekly for News 00"
    )
    assert (
        read_token(message.one_click_url.split("token=", 1)[1], secret=SECRET).scope
        == "all"
    )


def test_the_email_needs_a_place_with_news() -> None:
    with pytest.raises(ValueError):
        build_weekly_email(
            to="reader@example.test",
            user_id=1,
            places=[_quiet("q", "Quiet")],
            week=WEEK,
            site=SITE,
            secret=SECRET,
        )


def test_html_is_escaped() -> None:
    place = PlaceWeek(
        "p1",
        "Test <b>ville</b>",
        meeting_count=1,
        decisions=(
            Line('Approve "A" & <script>', 'https://video.example.test/?a=1&b="2"'),
        ),
        nickname='T-<script>Town',
    )
    message = build_weekly_email(
        to="reader@example.test",
        user_id=1,
        places=[place],
        week=WEEK,
        site=SITE,
        secret=SECRET,
    )
    assert "<script>" not in message.html and "<b>ville" not in message.html
    assert "Approve &quot;A&quot; &amp; &lt;script&gt;" in message.html
    assert "Around T-&lt;script&gt;Town" in message.html


def test_approved_nickname_appears_under_the_place_title() -> None:
    """#4399: weekly email shows Around [nickname] when place_nickname has one; nothing without."""
    with_nick = PlaceWeek(
        "p1",
        "Birmingham, Alabama",
        meeting_count=1,
        decisions=(Line("Budget", "https://video.example.test/1"),),
        nickname="The Magic City",
    )
    without = _news("p2", "Testville, Alabama")
    message = build_weekly_email(
        to="reader@example.test",
        user_id=1,
        places=[with_nick, without],
        week=WEEK,
        site=SITE,
        secret=SECRET,
    )
    assert "Around The Magic City" in message.text
    assert "Around The Magic City" in message.html
    # No nickname line for a place without one (only the Magic City line exists).
    assert message.text.count("Around ") == 1
    assert message.html.count("Around ") == 1


def test_place_weeks_carry_nicknames_from_the_lookup() -> None:
    edition = {
        "jurisdiction_id": "p1",
        "display_name": "Birmingham, AL",
        "edition_kind": "place",
        "meeting_count": 1,
        "decision_count": 0,
    }
    weeks = place_weeks(
        [edition],
        [],
        {"p1": "Birmingham, Alabama", "p2": "Quietville, Alabama"},
        today=WEEK,
        nicknames={"p1": "The Magic City", "p2": "  "},
    )
    assert weeks["p1"].nickname == "The Magic City"
    assert weeks["p2"].nickname is None  # blank lookup → no line


def test_the_built_message_passes_the_can_spam_builder() -> None:
    fake = FakeTransport()
    message = build_weekly_email(
        to="reader@example.test",
        user_id=3,
        places=[_news("p1", "Testville")],
        week=WEEK,
        site=SITE,
        secret=SECRET,
    )
    result = send(message, settings=SETTINGS, transport=fake)
    assert result.ok
    mime = fake.sent[0]
    assert mime["Subject"] == "Our Town Weekly · Testville · 7–13 December 2026"
    assert mime["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    text = mime.get_body(("plain",)).get_content()
    assert (
        "Stop Our Town Weekly for Testville: https://site.example.test/unsubscribe?token="
        in text
    )
    assert "1 Test Street, Testville, AL 00000" in text


def test_week_arguments() -> None:
    assert last_full_week(date(2026, 12, 14)) == date(
        2026, 12, 7
    )  # a Monday: the week that just ended
    assert last_full_week(date(2026, 12, 20)) == date(
        2026, 12, 7
    )  # a Sunday: that week hasn't ended
    assert weekly_email._parse_week(None, date(2026, 12, 15)) == date(2026, 12, 7)
    assert weekly_email._parse_week("2026-12-07", date(2026, 12, 15)) == date(
        2026, 12, 7
    )
    with pytest.raises(SystemExit, match="Monday"):
        weekly_email._parse_week("2026-12-08", date(2026, 12, 15))
    with pytest.raises(SystemExit):
        weekly_email._parse_week("next week", date(2026, 12, 15))


def test_pace_from_env() -> None:
    assert Pace.from_env({}) == Pace(30, 100)
    assert Pace.from_env(
        {"EMAIL_RATE_PER_MINUTE": "10", "EMAIL_RATE_PER_HOUR": "50"}
    ) == Pace(10, 50)
    assert Pace(30, 100).gap_seconds == 2.0
    for bad in ("0", "-1", "lots"):
        with pytest.raises(SystemExit):
            Pace.from_env({"EMAIL_RATE_PER_HOUR": bad})


def test_database_urls_are_checked_without_printing_them(monkeypatch) -> None:
    monkeypatch.delenv("API_DATABASE_URL", raising=False)
    with pytest.raises(SystemExit, match="API_DATABASE_URL is not set"):
        weekly_email._dsn("API_DATABASE_URL")
    monkeypatch.setenv("API_DATABASE_URL", "mysql://marker-host.example.test/x")
    with pytest.raises(SystemExit) as exc:
        weekly_email._dsn("API_DATABASE_URL")
    assert "marker-host" not in str(exc.value)
    monkeypatch.setenv(
        "API_DATABASE_URL", "postgresql+psycopg2://db.example.test:5432/api"
    )
    assert (
        weekly_email._dsn("API_DATABASE_URL") == "postgresql://db.example.test:5432/api"
    )


def test_the_summary_holds_counts_only() -> None:
    counts = RunCounts(readers=3, to_send=2, quiet=1)
    counts.places_per_email.update({1: 1, 3: 1})
    line = counts.summary(WEEK, dry_run=True)
    assert line == (
        "weekly email 2026-12-07 (dry run, nothing sent or written): 2 would get an email (1 place: 1, 3 places: 1); "
        "3 readers with it on, 1 quiet, 0 already done"
    )
    assert "@" not in counts.summary(WEEK, dry_run=False)


def test_the_cli_rejects_a_bad_only_user() -> None:
    with pytest.raises(SystemExit):
        weekly_email.main(["--only-user", "0"])
