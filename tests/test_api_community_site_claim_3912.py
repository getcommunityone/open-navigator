"""#3912: a government claims its hosted community page through an official's address (the person-claim check).

The warehouse is a fake asyncpg pool; the claim table runs on in-memory SQLite; auth is the real ``require_auth``."""

from __future__ import annotations

import asyncio
import hashlib
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import api.routes.community_sites as cs
from api.auth import create_access_token
from api.database import get_db
from api.models import CommunitySiteClaim, User
from api.routes import community_site_claims as claims

TOWN = "town-zz-testville"  # a government with no website: eligible for a hosted page
GROUP = "cdp-zz-elmwood"  # a community (not a government)
GONE = "town-zz-hidden"  # taken down
OFFICIAL_EMAIL = "Clerk@Testville.ZZ.us"


def _hash(email: str) -> str:
    return hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()


class Conn:
    def __init__(self) -> None:
        self.places = {TOWN: True, GROUP: False, GONE: True}
        self.hidden = {GONE}
        self.officials = {
            TOWN: [
                {"person_id": "ocd-person/no-email", "email_sha256": None},
                {"person_id": "ocd-person/clerk", "email_sha256": _hash(OFFICIAL_EMAIL)},
            ]
        }
        self.sql: list[str] = []

    async def execute(self, sql: str, *args: Any) -> str:
        return "OK"

    async def fetchrow(self, sql: str, *args: Any):
        self.sql.append(sql)
        if "community_site_takedown" in sql:
            return {"?column?": 1} if args[0] in self.hidden else None
        if "FROM public.jurisdictions" in sql:
            jid = args[0]
            return {"jurisdiction_id": jid, "is_government": self.places[jid]} if jid in self.places else None
        raise AssertionError(sql)

    async def fetch(self, sql: str, *args: Any):
        self.sql.append(sql)
        assert "person_government" in sql and "is_current" in sql
        return self.officials.get(args[0], [])


class _Acquire:
    def __init__(self, conn: Conn) -> None:
        self.conn = conn

    async def __aenter__(self) -> Conn:
        return self.conn

    async def __aexit__(self, *_: object) -> None:
        return None


class Pool:
    def __init__(self, conn: Conn) -> None:
        self.conn = conn

    def acquire(self) -> _Acquire:
        return _Acquire(self.conn)


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    for model in (User, CommunitySiteClaim):
        model.__table__.create(engine)
    session = sessionmaker(bind=engine)()
    session.add_all([User(user_id=1, email="clerk@testville.zz.us"), User(user_id=2, email="someone@example.com")])
    session.commit()
    yield session
    session.close()


@pytest.fixture()
def conn(monkeypatch) -> Conn:
    c = Conn()

    async def pool() -> Pool:
        return Pool(c)

    monkeypatch.setattr(claims, "get_db_pool", pool)
    monkeypatch.setattr(cs, "_takedown_table_ready", True)
    return c


@pytest.fixture()
def call(db_session, conn):
    app = FastAPI()
    app.include_router(claims.router, prefix="/api")

    def _db():
        yield db_session

    app.dependency_overrides[get_db] = _db

    def _call(method: str, path: str, user_id: int | None = None) -> httpx.Response:
        headers = {"Authorization": f"Bearer {create_access_token({'sub': str(user_id)})}"} if user_id else {}

        async def go() -> httpx.Response:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.request(method, path, headers=headers)

        return asyncio.run(go())

    return _call


def test_sign_in_is_required(call) -> None:
    assert call("POST", f"/api/community-sites/{TOWN}/claim").status_code == 401
    assert call("GET", f"/api/community-sites/{TOWN}/claim").status_code == 401


def test_an_officials_address_verifies_the_claim(call, db_session) -> None:
    r = call("POST", f"/api/community-sites/{TOWN}/claim", user_id=1)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "verified" and body["verified_via"] == "official_email"
    assert body["jurisdiction_id"] == TOWN
    # Neither the email, any hash nor the matched official goes back to the client.
    assert "testville.zz.us" not in r.text.lower() and _hash(OFFICIAL_EMAIL) not in r.text and "person_id" not in body
    stored = db_session.query(CommunitySiteClaim).one()
    assert stored.person_id == "ocd-person/clerk"


def test_any_other_address_waits_for_review(call) -> None:
    body = call("POST", f"/api/community-sites/{TOWN}/claim", user_id=2).json()
    assert body["status"] == "pending" and body["verified_via"] is None


def test_a_repeat_claim_keeps_one_row(call, db_session) -> None:
    call("POST", f"/api/community-sites/{TOWN}/claim", user_id=2)
    call("POST", f"/api/community-sites/{TOWN}/claim", user_id=2)
    assert db_session.query(CommunitySiteClaim).count() == 1


def test_a_rejected_claim_stays_rejected(call, db_session) -> None:
    call("POST", f"/api/community-sites/{TOWN}/claim", user_id=1)
    db_session.query(CommunitySiteClaim).update({"status": "rejected"})
    db_session.commit()
    assert call("POST", f"/api/community-sites/{TOWN}/claim", user_id=1).json()["status"] == "rejected"


def test_a_community_page_has_no_owner(call, db_session) -> None:
    r = call("POST", f"/api/community-sites/{GROUP}/claim", user_id=1)
    assert r.status_code == 409
    assert db_session.query(CommunitySiteClaim).count() == 0


def test_unknown_and_taken_down_pages(call, db_session) -> None:
    assert call("POST", "/api/community-sites/nowhere/claim", user_id=1).status_code == 404
    gone = call("POST", f"/api/community-sites/{GONE}/claim", user_id=1)
    assert gone.status_code == 410 and gone.json()["detail"]["hidden"] is True
    assert db_session.query(CommunitySiteClaim).count() == 0


def test_get_reads_only_my_claim(call) -> None:
    assert call("GET", f"/api/community-sites/{TOWN}/claim", user_id=1).json() is None
    call("POST", f"/api/community-sites/{TOWN}/claim", user_id=1)
    assert call("GET", f"/api/community-sites/{TOWN}/claim", user_id=1).json()["status"] == "verified"
    assert call("GET", f"/api/community-sites/{TOWN}/claim", user_id=2).json() is None


def test_matching_compares_hashes_only() -> None:
    officials = [{"person_id": "a", "email_sha256": None}, {"person_id": "b", "email_sha256": _hash("x@y.gov")}]
    assert claims.matching_official(officials, _hash(" X@Y.gov ")) == "b"
    assert claims.matching_official(officials, None) is None
    assert claims.matching_official(officials, _hash("other@y.gov")) is None


def test_registered_and_runtime_owned() -> None:
    from hosting.neon.sync_public_to_neon import RUNTIME_OWNED

    from api.data_version import RUNTIME_WRITTEN_TABLES
    from api.main import app

    paths = {getattr(r, "path", "") for r in app.routes}
    assert "/api/community-sites/{jurisdiction_id}/claim" in paths
    assert "community_site_claim" in RUNTIME_OWNED and "community_site_claim" in RUNTIME_WRITTEN_TABLES
