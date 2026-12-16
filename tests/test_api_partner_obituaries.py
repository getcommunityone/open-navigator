"""#3241: the partner obituary submission API (create, update, archive), its key check, licence check and limit."""

from __future__ import annotations

import asyncio
import uuid

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.database import get_db
from api.main import app
from api.models import Obituary, ObituaryPartner
from api.routes import obituary_partners as op

CLEAN_TEXT = (
    "Jane Doe of Testville passed away on December 1, 2026. She taught school for thirty years. "
    "She is survived by her husband, Robert Smith."
)
FLAGGED_TEXT = "Jane Doe of Testville died on December 1, 2026, after a long battle with cancer."


class Client:
    """Sync client over httpx.ASGITransport (starlette's TestClient breaks on httpx 0.28)."""

    def __init__(self, asgi_app):
        self._app = asgi_app

    def request(self, method: str, url: str, **kwargs) -> httpx.Response:
        async def go() -> httpx.Response:
            transport = httpx.ASGITransport(app=self._app)
            async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as c:
                return await c.request(method, url, **kwargs)

        return asyncio.run(go())


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    ObituaryPartner.__table__.create(engine)
    Obituary.__table__.create(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


@pytest.fixture()
def client(db_session):
    def _db():
        yield db_session

    op.clear_partner_rate_limits()
    app.dependency_overrides[get_db] = _db
    yield Client(app)
    app.dependency_overrides.clear()
    op.clear_partner_rate_limits()


def _partner(db, *, verified: bool) -> tuple[ObituaryPartner, str]:
    key = op.new_api_key()
    partner = ObituaryPartner(name="Test Funeral Home", verified=verified, api_key_hash=op.hash_api_key(key))
    db.add(partner)
    db.commit()
    return partner, key


def _auth(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


def _body(**kw) -> dict:
    base = {
        "full_name": "Jane Doe",
        "death_date": "2026-12-01",
        "obituary_text": CLEAN_TEXT,
        "confirm_open_license": True,
    }
    base.update(kw)
    return base


URL = "/api/v1/partners/obituaries"


def test_verified_partner_notice_is_published_after_redact(client, db_session) -> None:
    _, key = _partner(db_session, verified=True)
    resp = client.request(
        "POST",
        URL,
        headers=_auth(key),
        json=_body(state_code="al", city="Testville", license_type="CC0", age=84, birth_date="1942-03-04"),
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert set(body) == {"id", "slug", "status", "url", "privacy_flags"}
    assert body["status"] == "published" and body["privacy_flags"] == []
    assert body["slug"] == "jane-doe-2026" and body["url"].endswith("/obituaries/jane-doe-2026")
    row = db_session.get(Obituary, uuid.UUID(body["id"]))
    assert row.published_at is not None and row.license_type == "CC0"
    assert row.state_code == "AL" and row.state == "Alabama"
    # The served copy has the living husband as "First L."; the submitted text is kept privately as sent.
    assert "Robert S." in row.obituary_text and "Robert Smith" not in row.obituary_text
    assert "Jane Doe" in row.obituary_text
    assert row.submitted_text == CLEAN_TEXT


def test_unverified_partner_notice_waits_for_review(client, db_session) -> None:
    _, key = _partner(db_session, verified=False)
    resp = client.request("POST", URL, headers=_auth(key), json=_body())
    assert resp.status_code == 201, resp.text
    assert resp.json()["status"] == "pending_review"
    assert db_session.query(Obituary).one().published_at is None


def test_any_privacy_flag_sends_a_verified_partner_notice_to_moderation(client, db_session) -> None:
    _, key = _partner(db_session, verified=True)
    resp = client.request("POST", URL, headers=_auth(key), json=_body(obituary_text=FLAGGED_TEXT))
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["status"] == "pending_review"
    assert "health" in {f["kind"] for f in body["privacy_flags"]}


@pytest.mark.parametrize("value", [False, "true", 1, None])
def test_licence_must_be_confirmed_exactly_true(client, db_session, value) -> None:
    _, key = _partner(db_session, verified=True)
    resp = client.request("POST", URL, headers=_auth(key), json=_body(confirm_open_license=value))
    assert resp.status_code == 422
    assert db_session.query(Obituary).count() == 0


def test_missing_licence_confirmation_is_refused(client, db_session) -> None:
    _, key = _partner(db_session, verified=True)
    body = _body()
    del body["confirm_open_license"]
    assert client.request("POST", URL, headers=_auth(key), json=body).status_code == 422


@pytest.mark.parametrize(
    "bad",
    [
        {"photo_url": "http://example.com/a.jpg"},
        {"license_type": "all-rights-reserved"},
        {"state_code": "ZZ"},
        {"full_name": "   "},
        {"birth_date": "2027-01-01"},
        {"unknown_field": "x"},
        {"service_details": {"livestream_url": "http://example.com/live"}},
    ],
)
def test_bad_bodies_are_refused(client, db_session, bad) -> None:
    _, key = _partner(db_session, verified=True)
    assert client.request("POST", URL, headers=_auth(key), json=_body(**bad)).status_code == 422


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer obp_not-a-key"}, {"Authorization": "Basic abc"}])
def test_unknown_or_missing_key_gets_401(client, db_session, headers) -> None:
    _partner(db_session, verified=True)
    resp = client.request("POST", URL, headers=headers, json=_body())
    assert resp.status_code == 401
    assert db_session.query(Obituary).count() == 0


def test_same_name_and_year_get_distinct_slugs(client, db_session) -> None:
    _, key = _partner(db_session, verified=True)
    a = client.request("POST", URL, headers=_auth(key), json=_body()).json()
    b = client.request("POST", URL, headers=_auth(key), json=_body()).json()
    assert a["slug"] == "jane-doe-2026" and b["slug"].startswith("jane-doe-2026-") and a["slug"] != b["slug"]


def test_service_details_are_stored(client, db_session) -> None:
    _, key = _partner(db_session, verified=True)
    details = {"date": "2026-12-06", "time": "2 p.m.", "location_name": "Testville Funeral Home"}
    resp = client.request("POST", URL, headers=_auth(key), json=_body(service_details=details))
    assert resp.status_code == 201, resp.text
    assert db_session.query(Obituary).one().service_details == details


@pytest.mark.parametrize(
    "details, flagged",
    [
        ({"location_name": "First Baptist Church", "address": "100 Main St"}, False),
        ({"location_name": "Testville Funeral Home", "address": "200 Oak Ave", "time": "2 p.m."}, False),
        ({"location_name": "the family home", "address": "12 Oak St"}, True),
        ({"address": "12 Oak St"}, True),
        ({"location_name": "the home of Mary Smith"}, True),
    ],
)
def test_service_details_free_text_is_checked(client, db_session, details, flagged) -> None:
    _, key = _partner(db_session, verified=True)
    body = client.request("POST", URL, headers=_auth(key), json=_body(service_details=details)).json()
    assert (body["status"] == "pending_review") is flagged, body
    # A flag names the field, never the private value.
    assert all("Oak" not in f["excerpt"] and "Mary" not in f["excerpt"] for f in body["privacy_flags"])


def test_an_edit_clears_an_earlier_review(client, db_session) -> None:
    from datetime import datetime, timezone

    _, key = _partner(db_session, verified=True)
    created = client.request("POST", URL, headers=_auth(key), json=_body()).json()
    row = db_session.get(Obituary, uuid.UUID(created["id"]))
    row.reviewed_at, row.reviewed_by = datetime.now(timezone.utc), "moderator"
    db_session.commit()
    assert client.request("PUT", f"{URL}/{created['id']}", headers=_auth(key), json=_body()).status_code == 200
    db_session.refresh(row)
    assert row.reviewed_at is None and row.reviewed_by is None


def test_partner_updates_its_own_notice_and_redact_runs_again(client, db_session) -> None:
    _, key = _partner(db_session, verified=True)
    created = client.request("POST", URL, headers=_auth(key), json=_body()).json()
    resp = client.request(
        "PUT", f"{URL}/{created['id']}", headers=_auth(key), json=_body(obituary_text=FLAGGED_TEXT, city="Newtown")
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "pending_review" and resp.json()["slug"] == created["slug"]
    row = db_session.get(Obituary, uuid.UUID(created["id"]))
    assert row.city == "Newtown" and row.published_at is None and row.submitted_text == FLAGGED_TEXT


def test_update_still_needs_the_licence(client, db_session) -> None:
    _, key = _partner(db_session, verified=True)
    created = client.request("POST", URL, headers=_auth(key), json=_body()).json()
    resp = client.request("PUT", f"{URL}/{created['id']}", headers=_auth(key), json=_body(confirm_open_license=False))
    assert resp.status_code == 422


def test_partner_archives_its_own_notice(client, db_session) -> None:
    _, key = _partner(db_session, verified=True)
    created = client.request("POST", URL, headers=_auth(key), json=_body()).json()
    resp = client.request("DELETE", f"{URL}/{created['id']}", headers=_auth(key))
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "archived"
    row = db_session.get(Obituary, uuid.UUID(created["id"]))
    assert row.status == "archived" and row.removed_at is not None
    # The row is kept (nothing deleted), and an archived notice can't be edited back to life.
    assert client.request("PUT", f"{URL}/{created['id']}", headers=_auth(key), json=_body()).status_code == 409
    assert client.request("DELETE", f"{URL}/{created['id']}", headers=_auth(key)).status_code == 200


def test_another_partners_notice_is_not_found(client, db_session) -> None:
    _, key_a = _partner(db_session, verified=True)
    _, key_b = _partner(db_session, verified=True)
    created = client.request("POST", URL, headers=_auth(key_a), json=_body()).json()
    assert client.request("PUT", f"{URL}/{created['id']}", headers=_auth(key_b), json=_body()).status_code == 404
    assert client.request("DELETE", f"{URL}/{created['id']}", headers=_auth(key_b)).status_code == 404
    assert client.request("DELETE", f"{URL}/{uuid.uuid4()}", headers=_auth(key_a)).status_code == 404
    assert db_session.get(Obituary, uuid.UUID(created["id"])).status == "published"


def test_sixty_requests_a_minute_per_partner(client, db_session, monkeypatch) -> None:
    monkeypatch.setattr(op, "PARTNER_RATE_LIMIT", 3)
    _, key_a = _partner(db_session, verified=True)
    _, key_b = _partner(db_session, verified=True)
    for _ in range(3):
        assert client.request("POST", URL, headers=_auth(key_a), json=_body()).status_code == 201
    over = client.request("POST", URL, headers=_auth(key_a), json=_body())
    assert over.status_code == 429 and "try again in" in over.text
    # The limit is per partner.
    assert client.request("POST", URL, headers=_auth(key_b), json=_body()).status_code == 201


def test_default_limit_is_sixty() -> None:
    assert op.PARTNER_RATE_LIMIT == 60


def test_routes_are_registered_in_both_apps() -> None:
    from api.app import app as full_app

    for a in (app, full_app):
        paths = {getattr(r, "path", "") for r in a.routes}
        assert URL in paths and f"{URL}/{{obituary_id}}" in paths


def test_slug_base_folds_accents_and_punctuation() -> None:
    from datetime import date

    assert op.slug_base("José  O'Neil-Ruiz", date(2026, 1, 2)) == "jose-o-neil-ruiz-2026"
    assert op.slug_base("李", date(2026, 1, 2)) == "notice-2026"
