"""#3242: the free public obituary API and RSS feed (api/routes/public_obituaries.py, api/public_cors.py).

Runs on the real ``api.main`` app (so the CORS middleware order and the rate limit are the served ones), with an
in-memory SQLite copy of ``obituary`` and ``obituary_partner`` and synthetic notices. Postgres full-text search
(``websearch_to_tsquery``, ``ts_headline``) is not exercised here; SQLite uses the word-match fallback.
"""

from __future__ import annotations

import asyncio
import uuid
import xml.etree.ElementTree as ET
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.database import get_db
from api.main import app
from api.models import Obituary, ObituaryPartner
from api.routes.public_obituaries import FEED_SIZE

BASE = "/api/v1/public/obituaries"
PRIVATE = (
    "submitted_text",
    "submitter_email",
    "privacy_flags",
    "reviewed_by",
    "reviewed_at",
    "rights_confirmed",
)
PRIVATE_TEXT = "PRIVATE-SUBMITTED-TEXT-DO-NOT-SERVE"
PRIVATE_EMAIL = "submitter@example.test"
NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)


def _notice(
    slug: str, *, status: str = "published", hours_ago: int = 0, **kw
) -> Obituary:
    return Obituary(
        id=kw.pop("id", uuid.uuid4()),
        slug=slug,
        full_name=kw.pop("full_name", f"Test Person {slug}"),
        death_date=kw.pop("death_date", date(2026, 12, 1)),
        city=kw.pop("city", "Tuscaloosa"),
        state_code=kw.pop("state_code", "AL"),
        state=kw.pop("state", "Alabama"),
        submitted_text=PRIVATE_TEXT,
        obituary_text=kw.pop("obituary_text", f"A synthetic notice for {slug}."),
        license_type=kw.pop("license_type", "CC-BY-4.0"),
        rights_confirmed=True,
        status=status,
        privacy_flags={"flag": "private"},
        submitter_email=PRIVATE_EMAIL,
        published_at=None
        if status == "pending_review"
        else NOW - timedelta(hours=hours_ago),
        updated_at=NOW,
        **kw,
    )


@pytest.fixture()
def db():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    ObituaryPartner.__table__.create(engine)
    Obituary.__table__.create(engine)
    session = sessionmaker(bind=engine)()
    partner = ObituaryPartner(
        partner_id=uuid.uuid4(),
        name="Test Funeral Home",
        website_url="https://funeral.example.test",
        api_key_hash="hash-1",
    )
    session.add(partner)
    session.add_all(
        [
            _notice(
                "alpha",
                hours_ago=1,
                full_name="Alice Alpha",
                obituary_text="She loved gardening and the river.",
                source_partner_id=partner.partner_id,
                service_details={"date": "2026-12-12", "secret": "x"},
            ),
            _notice(
                "beta",
                hours_ago=2,
                full_name="Bob Beta",
                city="Mobile",
                death_date=date(2026, 11, 1),
                license_type="CC0",
            ),
            _notice(
                "gamma",
                hours_ago=3,
                full_name="Carol Gamma",
                state_code="GA",
                state="Georgia",
                city="Athens",
            ),
            _notice("pending", status="pending_review"),
            _notice("archived", status="archived", hours_ago=4),
            _notice("removed", hours_ago=5, removed_at=NOW),
        ]
    )
    session.commit()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture()
def client(db):
    def _db():
        yield db

    app.dependency_overrides[get_db] = _db
    try:
        yield _Client()
    finally:
        app.dependency_overrides.pop(get_db, None)


class _Client:
    def request(self, method: str, url: str, **kw) -> httpx.Response:
        async def go():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://testserver"
            ) as c:
                return await c.request(method, url, **kw)

        return asyncio.run(go())

    def get(self, url: str, **kw) -> httpx.Response:
        return self.request("GET", url, **kw)


def _slugs(res: httpx.Response) -> list[str]:
    return [i["slug"] for i in res.json()["items"]]


def test_list_serves_published_only_newest_first(client) -> None:
    res = client.get(BASE)
    assert res.status_code == 200
    body = res.json()
    assert _slugs(res) == ["alpha", "beta", "gamma"]
    assert (body["page"], body["limit"], body["total"]) == (1, 20, 3)


def test_paging_and_limit(client) -> None:
    res = client.get(BASE, params={"limit": 2, "page": 2})
    assert _slugs(res) == ["gamma"]
    assert res.json()["total"] == 3
    assert client.get(BASE, params={"limit": 101}).status_code == 422
    assert client.get(BASE, params={"page": 0}).status_code == 422


def test_filters(client) -> None:
    assert _slugs(client.get(BASE, params={"state_code": "ga"})) == ["gamma"]
    assert _slugs(client.get(BASE, params={"city": "mobile"})) == ["beta"]
    assert _slugs(client.get(BASE, params={"since_date": "2026-11-15"})) == [
        "alpha",
        "gamma",
    ]


def test_search_finds_name_or_text_and_shows_the_passage(client) -> None:
    res = client.get(BASE, params={"q": "gardening"})
    assert _slugs(res) == ["alpha"]
    assert "<mark>gardening</mark>" in res.json()["items"][0]["match_snippet"]
    assert _slugs(client.get(BASE, params={"q": "Carol"})) == ["gamma"]
    assert _slugs(client.get(BASE, params={"q": "nothing-matches-this"})) == []
    # No search, no snippet.
    assert client.get(BASE).json()["items"][0]["match_snippet"] is None


def test_object_shape_licence_and_source(client) -> None:
    items = {i["slug"]: i for i in client.get(BASE).json()["items"]}
    alpha, beta = items["alpha"], items["beta"]
    assert alpha["url"].endswith("/obituaries/alpha")
    assert alpha["source"] == {
        "type": "partner",
        "name": "Test Funeral Home",
        "website_url": "https://funeral.example.test",
    }
    assert alpha["license_type"] == "CC-BY-4.0"
    assert alpha["license_url"] == "https://creativecommons.org/licenses/by/4.0/"
    assert (
        alpha["attribution"]
        == "Obituary of Alice Alpha, from Test Funeral Home via CommunityOne, CC BY 4.0"
    )
    assert alpha["service_details"] == {
        "date": "2026-12-12"
    }  # unknown keys are dropped
    assert beta["source"] == {"type": "family"}
    assert beta["license_url"] == "https://creativecommons.org/publicdomain/zero/1.0/"
    assert beta["attribution"] == "Obituary of Bob Beta, via CommunityOne, CC0 1.0"
    for item in items.values():
        assert {
            "license_type",
            "license_url",
            "attribution",
            "state_code",
            "state",
        } <= item.keys()


def test_private_fields_never_appear(client, db) -> None:
    alpha_id = str(db.query(Obituary).filter_by(slug="alpha").one().id)
    for res in (
        client.get(BASE),
        client.get(BASE, params={"q": "gardening"}),
        client.get(f"{BASE}/alpha"),
        client.get(f"{BASE}/{alpha_id}"),
        client.get("/obituaries/feed.xml"),
    ):
        assert res.status_code == 200
        for name in PRIVATE:
            assert f'"{name}"' not in res.text
        assert PRIVATE_TEXT not in res.text
        assert PRIVATE_EMAIL not in res.text


def test_detail_by_slug_or_id_and_404_when_not_published(client, db) -> None:
    alpha = db.query(Obituary).filter_by(slug="alpha").one()
    assert client.get(f"{BASE}/alpha").json()["id"] == str(alpha.id)
    assert client.get(f"{BASE}/{alpha.id}").json()["slug"] == "alpha"
    for slug in ("pending", "archived", "removed", "no-such-notice"):
        assert client.get(f"{BASE}/{slug}").status_code == 404
    hidden = db.query(Obituary).filter_by(slug="archived").one()
    assert client.get(f"{BASE}/{hidden.id}").status_code == 404


def test_feed_is_rss_2_with_self_link(client) -> None:
    res = client.get("/obituaries/feed.xml")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("application/rss+xml")
    root = ET.fromstring(res.content)
    assert root.tag == "rss" and root.attrib["version"] == "2.0"
    channel = root.find("channel")
    for tag in ("title", "link", "description", "lastBuildDate"):
        assert channel.find(tag) is not None and channel.find(tag).text
    self_link = channel.find("{http://www.w3.org/2005/Atom}link")
    assert self_link.attrib["rel"] == "self"
    assert self_link.attrib["href"].endswith("/obituaries/feed.xml")
    items = channel.findall("item")
    assert [i.find("guid").text.rsplit("/", 1)[-1] for i in items] == [
        "alpha",
        "beta",
        "gamma",
    ]
    assert all(i.find("pubDate").text.endswith("+0000") for i in items)
    assert "CC BY 4.0" in items[0].find("description").text


def test_feed_keeps_the_latest_fifty(client, db) -> None:
    db.add_all(
        [_notice(f"bulk-{n:02d}", hours_ago=10 + n) for n in range(FEED_SIZE + 5)]
    )
    db.commit()
    root = ET.fromstring(client.get("/obituaries/feed.xml").content)
    assert len(root.find("channel").findall("item")) == FEED_SIZE


def test_open_cors_on_public_routes_only(client) -> None:
    origin = {"Origin": "https://news.example.test"}
    for path in (BASE, f"{BASE}/alpha", "/obituaries/feed.xml"):
        res = client.get(path, headers=origin)
        assert res.headers.get("access-control-allow-origin") == "*", path
        assert "access-control-allow-credentials" not in res.headers, path
        assert "Retry-After" in res.headers.get("access-control-expose-headers", "")
    pre = client.request(
        "OPTIONS", BASE, headers={**origin, "Access-Control-Request-Method": "GET"}
    )
    assert pre.status_code == 204
    assert pre.headers["access-control-allow-origin"] == "*"
    assert "access-control-allow-credentials" not in pre.headers
    # Any other route keeps the site's allowlist: a stranger's origin gets no CORS grant.
    other = client.get("/api/health", headers=origin)
    assert other.headers.get("access-control-allow-origin") is None
    other_pre = client.request(
        "OPTIONS",
        "/api/health",
        headers={**origin, "Access-Control-Request-Method": "GET"},
    )
    assert other_pre.headers.get("access-control-allow-origin") != "*"
    # And our own origin keeps credentials there.
    own = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert own.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert own.headers.get("access-control-allow-credentials") == "true"


def test_rate_limit_is_100_a_minute() -> None:
    from api.main import rate_limit_config

    for path in (BASE, f"{BASE}/alpha", "/obituaries/feed.xml"):
        rule = rate_limit_config.rule_for(path)
        assert (rule.limit, rule.period, rule.burst) == (100, 60.0, 100), path
