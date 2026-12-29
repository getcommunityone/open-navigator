"""#4295: alerts on the website, on Postgres (migration 133, core_lib.notify.site_alerts, api/routes/site_alerts.py).

The same synthetic readers, follows and agenda items as ``test_topic_alerts_db`` (fresh databases inside the throwaway
cluster), with migration 133 applied. Nothing touches the network, and the website's own path sends no email.
"""

from __future__ import annotations

import asyncio
import contextlib
from datetime import date
from types import SimpleNamespace

import asyncpg
import httpx
import pytest
from core_lib.email import FakeTransport
from core_lib.notify.site_alerts import SiteAlerts, mark_read, site_alerts
from fastapi import FastAPI

from api.auth import get_current_user
from api.routes import site_alerts as route
from tests.db.test_topic_alerts_db import (  # noqa: F401  (dbs and caplog are fixtures)
    SERVING,
    TODAY,
    _by_to,
    _daily,
    _html,
    _migration,
    _rows,
    _run,
    _weekly,
    caplog,
    dbs,
)

pytestmark = pytest.mark.db


async def _no_officials() -> None:
    """The route reads the officials from its own database, which these tests don't have."""


@pytest.fixture()
def site_dbs(dbs):  # noqa: F811
    asyncio.run(_run(dbs[0], _migration("133")))
    return dbs


def _alerts(dbs, user_id: int, today: date = TODAY) -> SiteAlerts:  # noqa: F811
    async def go():
        api, serving = await asyncpg.connect(dbs[0]), await asyncpg.connect(dbs[1])
        try:
            return await site_alerts(api, serving, user_id=user_id, today=today)
        finally:
            await api.close()
            await serving.close()

    return asyncio.run(go())


def _read(dbs, user_id: int) -> int:  # noqa: F811
    async def go():
        api = await asyncpg.connect(dbs[0])
        try:
            return await mark_read(api, user_id=user_id)
        finally:
            await api.close()

    return asyncio.run(go())


def _ids(found: SiteAlerts) -> list[str]:
    return [a.item.topic_upcoming_id for a in found.alerts]


def test_a_reader_sees_confirmed_items_only_soonest_first(site_dbs):
    found = _alerts(site_dbs, 1)
    assert _ids(found) == ["u-agenda", "u-notice"]
    assert found.unread == 2
    first = found.alerts[0]
    assert first.topic_name == "Data centers"
    assert (first.item.title, first.item.where) == ("Regular meeting", "Testville, AL")
    assert (first.item.body, first.item.time) == ("Test City Council", "6:00 PM")
    assert found.alerts[1].item.tentative


def test_opening_twice_records_each_match_once_and_only_for_this_reader(site_dbs):
    _alerts(site_dbs, 1)
    _alerts(site_dbs, 1)
    assert _rows(
        site_dbs[0], "SELECT user_id, count(*) FROM alert_match GROUP BY 1"
    ) == [(1, 2)]


def test_reading_clears_new_for_this_reader_alone_and_a_later_item_is_new(site_dbs):
    _alerts(site_dbs, 1)
    _alerts(site_dbs, 2)
    assert _read(site_dbs, 1) == 2
    assert _read(site_dbs, 1) == 0
    assert _alerts(site_dbs, 1).unread == 0
    assert _alerts(site_dbs, 2).unread == 2
    asyncio.run(
        _run(
            site_dbs[1],
            "INSERT INTO topic_upcoming VALUES ('u-later', 100001, 'data-centers', 'meeting', 'agenda_text', "
            "'2026-12-20', NULL, 'test_place_a', NULL, 'AL', NULL, 'A later meeting', "
            "'https://agenda.example.test/later', 'Agenda', 'LATER PASSAGE', false)",
        )
    )
    again = _alerts(site_dbs, 1)
    assert again.unread == 1
    assert [a.is_new for a in again.alerts] == [False, False, True]


def test_stopping_email_or_an_unverified_address_does_not_hide_alerts_on_the_site(
    site_dbs,
):
    assert len(_alerts(site_dbs, 6).alerts) == 2  # stopped all email
    assert len(_alerts(site_dbs, 8).alerts) == 2  # sign-in not verified
    # And neither gets an email because of it.
    fake = FakeTransport()
    _weekly(site_dbs, transport=fake, send_mode=True)
    to = {address for _from, address in fake.envelopes}
    assert "reader-1@example.test" in to
    assert not to & {"reader-6@example.test", "reader-8@example.test"}


def test_the_page_can_say_what_is_missing(site_dbs):
    no_place, alerts_off = _alerts(site_dbs, 3), _alerts(site_dbs, 5)
    assert (no_place.follows_topic, no_place.follows_place) == (True, False)
    assert (alerts_off.follows_topic, alerts_off.follows_place) == (False, True)
    assert no_place.alerts == [] and alerts_off.alerts == []


def test_a_past_unconfirmed_or_switched_off_item_leaves_the_list(site_dbs):
    _alerts(site_dbs, 1)
    assert _ids(_alerts(site_dbs, 1, today=date(2026, 12, 17))) == ["u-notice"]
    asyncio.run(
        _run(
            site_dbs[1],
            "UPDATE topic_upcoming SET match_basis = 'place_discussed_before' WHERE topic_upcoming_id = 'u-notice'",
        )
    )
    after = _alerts(site_dbs, 1)
    assert _ids(after) == ["u-agenda"] and after.unread == 1
    asyncio.run(
        _run(
            site_dbs[0],
            "UPDATE social_follows SET notify = false WHERE follower_id = 1 AND target_type = 'topic'",
        )
    )
    assert _alerts(site_dbs, 1).alerts == []


def test_site_only_readers_get_no_topic_alert_email_weekly_or_daily(site_dbs):
    asyncio.run(
        _run(
            site_dbs[0],
            "INSERT INTO user_email_pref (user_id, alert_frequency) VALUES (1, 'site'), (2, 'site') "
            "ON CONFLICT (user_id) DO UPDATE SET alert_frequency = 'site'",
        )
    )
    weekly, daily = FakeTransport(), FakeTransport()
    _weekly(site_dbs, transport=weekly, send_mode=True)
    _daily(site_dbs, transport=daily, send_mode=True)
    assert daily.sent == []
    # Reader 1 still follows the place's weekly email: it goes, without the topic's alerts.
    mine = _html(_by_to(weekly)["reader-1@example.test"])
    assert "Council approves the test budget" in mine
    assert "agenda.example.test/1" not in mine
    assert _rows(
        site_dbs[0],
        "SELECT count(*) FROM alert_match WHERE user_id IN (1, 2) AND email_send_id IS NOT NULL",
    ) == [(0,)]
    assert _alerts(site_dbs, 1).unread == 2


def test_migration_133_runs_twice_keeps_the_check_and_leaves_site_alerts_out_of_the_email_count(
    site_dbs,
):
    asyncio.run(_run(site_dbs[0], _migration("133")))
    count = (
        "SELECT coalesce(sum(readers), 0)::int FROM email_subscription_daily_count "
        "WHERE kind = 'topic_alert'"
    )
    before = _rows(site_dbs[0], count)[0][0]
    asyncio.run(
        _run(
            site_dbs[0],
            "INSERT INTO user_email_pref (user_id, alert_frequency) VALUES (1, 'site')",
        )
    )
    assert _rows(site_dbs[0], count)[0][0] == before - 1
    with pytest.raises(asyncpg.CheckViolationError):
        asyncio.run(
            _run(site_dbs[0], "UPDATE user_email_pref SET alert_frequency = 'hourly'")
        )


# ------------------------------------------------------------------------------------------------------- the routes


def _call(
    dsn: str, monkeypatch, *calls: tuple[str, str], user_id: int | None = 1
) -> list[httpx.Response]:
    """Each (method, path) against the real routes, on one database, as the website's API has it."""

    class OnePool:
        @contextlib.asynccontextmanager
        async def acquire(self):
            conn = await asyncpg.connect(dsn)
            try:
                yield conn
            finally:
                await conn.close()

    async def pool():
        return OnePool()

    monkeypatch.setattr(route, "get_db_pool", pool)
    monkeypatch.setattr(route, "reader_today", lambda: TODAY)
    monkeypatch.setattr(route, "ensure_officials", _no_officials)
    app = FastAPI()
    app.include_router(route.router, prefix="/api")
    app.dependency_overrides[get_current_user] = (
        (lambda: SimpleNamespace(user_id=user_id))
        if user_id is not None
        else (lambda: None)
    )

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            return [await client.request(method, path) for method, path in calls]

    return asyncio.run(go())


def test_the_routes_list_then_mark_read_and_are_never_cached(site_dbs, monkeypatch):
    asyncio.run(_run(site_dbs[0], SERVING))
    first, read, second = _call(
        site_dbs[0],
        monkeypatch,
        ("GET", "/api/me/alerts"),
        ("POST", "/api/me/alerts/read"),
        ("GET", "/api/me/alerts"),
    )
    body = first.json()
    assert (body["unread"], body["total"]) == (2, 2)
    assert body["follows_topic"] and body["follows_place"]
    item = dict(body["items"][0])
    assert isinstance(item.pop("alert_match_id"), int)
    assert item == {
        "topic_slug": "data-centers",
        "topic_name": "Data centers",
        "title": "Regular meeting",
        "where": "Testville, AL",
        "body": "Test City Council",
        "date": "2026-12-16",
        "time": "6:00 PM",
        "tentative": False,
        "url": "https://agenda.example.test/1",
        "is_new": True,
        "kind": "meeting",
        "state_code": "AL",
        "jurisdiction_name": "Testville",
        "source_label": "Agenda",
    }
    assert read.json() == {"marked": 2}
    assert second.json()["unread"] == 0 and second.json()["total"] == 2
    assert {r.headers["cache-control"] for r in (first, read, second)} == {"no-store"}
    assert "PASSAGE" not in first.text


def test_signed_out_gets_401_and_writes_nothing(site_dbs, monkeypatch):
    got, post = _call(
        site_dbs[0],
        monkeypatch,
        ("GET", "/api/me/alerts"),
        ("POST", "/api/me/alerts/read"),
        user_id=None,
    )
    assert got.status_code == 401 and post.status_code == 401
    assert _rows(site_dbs[0], "SELECT count(*) FROM alert_match") == [(0,)]


def test_before_the_migration_the_routes_say_unavailable_without_the_user(
    dbs,  # noqa: F811
    monkeypatch,
    caplog,  # noqa: F811
):
    asyncio.run(_run(dbs[0], SERVING))
    got, post = _call(
        dbs[0],
        monkeypatch,
        ("GET", "/api/me/alerts"),
        ("POST", "/api/me/alerts/read"),
    )
    assert got.status_code == 503 and post.status_code == 503
    assert got.json() == {"detail": route.UNAVAILABLE}
    assert "UndefinedColumnError" in caplog.text and "user_id" not in caplog.text
