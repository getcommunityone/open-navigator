"""#3180: read every known meeting portal, and say how many upcoming meetings the run found."""

from datetime import date, timedelta

from scrapers.platforms.model import PlatformMeeting, PortalResult
from scrapers.platforms.run import build_parser, summarize


def test_known_sources_is_the_flag_and_data_center_still_works():
    assert build_parser().parse_args(["--known-sources"]).data_center is True
    assert build_parser().parse_args(["--data-center"]).data_center is True
    assert build_parser().parse_args([]).data_center is False


def _m(uid: str, jid: str, d: date, agenda: str | None) -> PlatformMeeting:
    return PlatformMeeting(platform="civicclerk", meeting_uid=uid, portal="x", jurisdiction_id=jid, meeting_date=d, agenda_url=agenda)


def test_summary_counts_upcoming_meetings_their_agendas_and_governments():
    today = date.today()
    a = PortalResult("civicclerk", "a", "https://a", "a_01", meetings=[
        _m("a:1", "a_01", today, "https://a/agenda/1"),
        _m("a:2", "a_01", today + timedelta(days=9), None),
        _m("a:3", "a_01", today - timedelta(days=3), "https://a/agenda/3"),
    ])
    b = PortalResult("granicus", "b", "https://b", "b_02", meetings=[_m("b:1", "b_02", today - timedelta(days=1), None)])
    s = summarize([a, b])
    assert s["governments"] == 2
    assert s["upcoming_meetings"] == 2
    assert s["upcoming_with_agenda_url"] == 1
    assert s["upcoming_governments"] == 1
