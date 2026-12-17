"""#2895: GET, POST and DELETE /api/me/places (api/routes/favorite_places.py), and account deletion removing them.

Offline: the rows live in an in-memory SQLite copy of ``user`` and ``user_locations`` (the ORM models) plus a small
``jurisdictions`` table standing in for ``public.jurisdictions``.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.auth import get_current_user
from api.database import get_db
from api.models import Base, NewsletterSignup, User, UserLocation
from api.routes import data_deletion, favorite_places
from api.routes.favorite_places import LIMIT_MESSAGE, MAX_FAVORITE_PLACES

JURISDICTIONS = [(f"place_{i}__01{i:05d}", f"Place {i}", "AL", "Alabama") for i in range(12)]


@pytest.fixture()
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    # SQLite has no split_part; this is Postgres's, for the positive part numbers the query uses.
    event.listen(
        engine,
        "connect",
        lambda c, _: c.create_function(
            "split_part", 3, lambda t, sep, n: None if t is None else (t.split(sep) + [""] * n)[n - 1]
        ),
    )
    Base.metadata.create_all(engine, tables=[User.__table__, UserLocation.__table__, NewsletterSignup.__table__])
    db = sessionmaker(bind=engine)()
    db.execute(
        text(
            "create table jurisdictions (jurisdiction_id text primary key, name text, display_name text, "
            "state_code text, state_name text, jurisdiction_type text, population integer, is_government boolean)"
        )
    )
    for jid, name, sc, st in JURISDICTIONS:
        db.execute(
            text("insert into jurisdictions values (:j, :n, null, :sc, :st, 'city', 1000, true)"),
            {"j": jid, "n": name, "sc": sc, "st": st},
        )
    # Two governments named Tuscaloosa: the county and the city. A saved "Tuscaloosa, AL" is the city.
    db.execute(
        text(
            "insert into jurisdictions values "
            "('tuscaloosa_county__01125', 'Tuscaloosa', 'Tuscaloosa County', 'AL', 'Alabama', 'county', 230000, true), "
            "('tuscaloosa_city__0177256', 'Tuscaloosa', null, 'AL', 'Alabama', 'city', 110000, true), "
            # A village the Census lists as a place, and the town that governs it.
            "('twin_village__2500001', 'Twinton', 'Twinton', 'MA', 'Massachusetts', 'city', 9000, false), "
            "('twin_town__2500100002', 'Twinton', 'Twinton', 'MA', 'Massachusetts', 'town', 34000, true), "
            "('metro__4700001', 'Metroville-Test metropolitan government (balance)', "
            "'Metroville (Metro Metroville and Test County)', 'TN', 'Tennessee', 'city', 600000, true)"
        )
    )
    db.add_all(
        [
            User(user_id=1, email="reader-1@example.test"),
            User(user_id=2, email="reader-2@example.test", oauth_provider="facebook", oauth_id="fb2"),
        ]
    )
    db.commit()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


def _app(db, user_id: int | None = 1) -> FastAPI:
    app = FastAPI()
    app.include_router(favorite_places.router, prefix="/api")
    app.include_router(data_deletion.router, prefix="/api")

    def _db():
        yield db

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_user] = (
        (lambda: SimpleNamespace(user_id=user_id)) if user_id is not None else (lambda: None)
    )
    return app


def _call(app: FastAPI, method: str, url: str, **kw) -> httpx.Response:
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as c:
            return await c.request(method, url, **kw)

    return asyncio.run(go())


def _save(app, jid):
    return _call(app, "POST", "/api/me/places", json={"jurisdiction_id": jid})


def test_signed_out_reader_gets_401(session):
    app = _app(session, user_id=None)
    assert _call(app, "GET", "/api/me/places").status_code == 401
    assert _save(app, JURISDICTIONS[0][0]).status_code == 401
    assert _call(app, "DELETE", f"/api/me/places/{JURISDICTIONS[0][0]}").status_code == 401


def test_add_list_remove(session):
    app = _app(session)
    r = _save(app, JURISDICTIONS[0][0])
    assert r.status_code == 201
    body = r.json()
    assert body["jurisdiction_id"] == JURISDICTIONS[0][0]
    assert body["name"] == "Place 0"
    assert body["state_code"] == "AL" and body["state"] == "Alabama"
    assert _save(app, JURISDICTIONS[1][0]).status_code == 201

    r = _call(app, "GET", "/api/me/places")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-store"
    assert r.json()["limit"] == MAX_FAVORITE_PLACES
    assert [p["jurisdiction_id"] for p in r.json()["places"]] == [JURISDICTIONS[0][0], JURISDICTIONS[1][0]]

    assert _call(app, "DELETE", f"/api/me/places/{JURISDICTIONS[0][0]}").status_code == 204
    assert [p["jurisdiction_id"] for p in _call(app, "GET", "/api/me/places").json()["places"]] == [JURISDICTIONS[1][0]]
    assert _call(app, "DELETE", f"/api/me/places/{JURISDICTIONS[0][0]}").status_code == 404


def test_only_the_jurisdiction_is_stored_never_coordinates(session):
    app = _app(session)
    _save(app, JURISDICTIONS[0][0])
    loc = session.query(UserLocation).one()
    assert loc.shared_level == "city"
    assert loc.latitude is None and loc.longitude is None and loc.place_fips is None


def test_saving_twice_is_a_no_op(session):
    app = _app(session)
    assert _save(app, JURISDICTIONS[0][0]).status_code == 201
    r = _save(app, JURISDICTIONS[0][0])
    assert r.status_code == 200
    assert r.json()["jurisdiction_id"] == JURISDICTIONS[0][0]
    assert session.query(UserLocation).count() == 1


def test_unknown_jurisdiction_is_404(session):
    app = _app(session)
    assert _save(app, "nowhere__0000000").status_code == 404
    assert session.query(UserLocation).count() == 0


def test_eleventh_place_is_refused_and_nothing_is_dropped(session):
    app = _app(session)
    for jid, *_ in JURISDICTIONS[:MAX_FAVORITE_PLACES]:
        assert _save(app, jid).status_code == 201
    r = _save(app, JURISDICTIONS[MAX_FAVORITE_PLACES][0])
    assert r.status_code == 422
    assert r.json()["detail"] == LIMIT_MESSAGE
    kept = [p["jurisdiction_id"] for p in _call(app, "GET", "/api/me/places").json()["places"]]
    assert kept == [j[0] for j in JURISDICTIONS[:MAX_FAVORITE_PLACES]]
    # Re-saving one already on the list is still a no-op at the limit, not a 422.
    assert _save(app, JURISDICTIONS[0][0]).status_code == 200


def test_another_users_places_are_unreachable(session):
    _save(_app(session, user_id=1), JURISDICTIONS[0][0])
    other = _app(session, user_id=2)
    assert _call(other, "GET", "/api/me/places").json()["places"] == []
    assert _call(other, "DELETE", f"/api/me/places/{JURISDICTIONS[0][0]}").status_code == 404
    assert session.query(UserLocation).filter(UserLocation.user_id == 1).count() == 1


def _signed(payload: dict, secret: str) -> str:
    enc = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    sig = hmac.new(secret.encode(), enc.encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(sig).decode().rstrip("=") + "." + enc


def test_account_deletion_removes_favorites(session, monkeypatch):
    monkeypatch.setenv("FACEBOOK_APP_SECRET", "test-secret")
    _save(_app(session, user_id=2), JURISDICTIONS[0][0])
    _save(_app(session, user_id=1), JURISDICTIONS[1][0])
    r = _call(
        _app(session),
        "POST",
        "/api/data-deletion/facebook",
        data={"signed_request": _signed({"algorithm": "HMAC-SHA256", "user_id": "fb2"}, "test-secret")},
    )
    assert r.status_code == 200
    session.expire_all()
    assert session.query(UserLocation).filter(UserLocation.user_id == 2).count() == 0
    assert session.query(UserLocation).filter(UserLocation.user_id == 1).count() == 1


def test_header_place_by_state_and_city_resolves_to_the_city(session):
    app = _app(session)
    r = _call(app, "POST", "/api/me/places", json={"state_code": "al", "city": "tuscaloosa"})
    assert r.status_code == 201
    assert r.json()["jurisdiction_id"] == "tuscaloosa_city__0177256"
    # The same place saved by id is the same favorite.
    assert _save(app, "tuscaloosa_city__0177256").status_code == 200
    assert _call(app, "POST", "/api/me/places", json={"state_code": "AL", "city": "Atlantis"}).status_code == 404


def test_a_place_is_required(session):
    app = _app(session)
    assert _call(app, "POST", "/api/me/places", json={}).status_code == 422
    assert _call(app, "POST", "/api/me/places", json={"city": "Tuscaloosa"}).status_code == 422
    assert _call(app, "POST", "/api/me/places", json={"state_code": "Alabama", "city": "X"}).status_code == 422


def test_a_place_followed_at_another_level_becomes_the_favorite(session):
    session.add(UserLocation(user_id=1, name="Place 0", shared_level="county", jurisdiction_id=JURISDICTIONS[0][0]))
    session.commit()
    app = _app(session)
    assert _save(app, JURISDICTIONS[0][0]).status_code == 201
    session.expire_all()
    rows = session.query(UserLocation).filter(UserLocation.user_id == 1).all()
    assert [(r.jurisdiction_id, r.shared_level) for r in rows] == [(JURISDICTIONS[0][0], "city")]


def test_unknown_place_is_404_even_at_the_limit(session):
    app = _app(session)
    for jid, *_ in JURISDICTIONS[:MAX_FAVORITE_PLACES]:
        _save(app, jid)
    assert _save(app, "nowhere__0000000").status_code == 404


def test_the_plain_name_is_stored_not_the_display_name(session):
    app = _app(session)
    r = _call(app, "POST", "/api/me/places", json={"jurisdiction_id": "tuscaloosa_county__01125"})
    assert r.json()["name"] == "Tuscaloosa"


def test_account_deletion_removes_a_pending_newsletter_signup(session, monkeypatch):
    # #4251: the address's pending email-only sign-up goes with the account; another address's stays.
    from datetime import UTC, datetime

    monkeypatch.setenv("FACEBOOK_APP_SECRET", "test-secret")
    now = datetime.now(UTC)
    for n, email in enumerate(("reader-2@example.test", "someone-else@example.test")):
        session.add(
            NewsletterSignup(
                email=email, jurisdiction_id="p", token_hash=f"h{n}", consent_version="v",
                consented_at=now, confirm_sent_at=now,
            )
        )
    session.commit()
    r = _call(
        _app(session),
        "POST",
        "/api/data-deletion/facebook",
        data={"signed_request": _signed({"algorithm": "HMAC-SHA256", "user_id": "fb2"}, "test-secret")},
    )
    assert r.status_code == 200
    session.expire_all()
    assert [s.email for s in session.query(NewsletterSignup)] == ["someone-else@example.test"]


def test_a_saved_name_finds_the_place_that_governs(session) -> None:
    assert favorite_places.resolve_city(session, "AL", "tuscaloosa") == "tuscaloosa_city__0177256"
    assert favorite_places.resolve_city(session, "MA", "Twinton") == "twin_town__2500100002"
    assert favorite_places.resolve_city(session, "TN", "Metroville") == "metro__4700001"
    assert favorite_places.resolve_city(session, "TN", "Nowhere") is None
