"""#3912: a verified claimant sets the government's own links and description, shown as "From [government]".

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
from api.models import CommunitySiteClaim, CommunitySiteStatement, User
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
                {
                    "person_id": "ocd-person/clerk",
                    "email_sha256": _hash(OFFICIAL_EMAIL),
                },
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
            return (
                {"jurisdiction_id": jid, "is_government": self.places[jid]}
                if jid in self.places
                else None
            )
        raise AssertionError(sql)

    async def fetchval(self, sql: str, *args: Any):
        self.sql.append(sql)
        assert "FROM public.jurisdictions" in sql
        return {TOWN: "Testville"}.get(args[0])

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
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    for model in (User, CommunitySiteClaim, CommunitySiteStatement):
        model.__table__.create(engine)
    session = sessionmaker(bind=engine)()
    session.add_all(
        [
            User(user_id=1, email="clerk@testville.zz.us"),
            User(user_id=2, email="someone@example.com"),
        ]
    )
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

    def _call(
        method: str, path: str, user_id: int | None = None, body: Any = None
    ) -> httpx.Response:
        headers = (
            {"Authorization": f"Bearer {create_access_token({'sub': str(user_id)})}"}
            if user_id
            else {}
        )

        async def go() -> httpx.Response:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://t"
            ) as c:
                return await c.request(method, path, headers=headers, json=body)

        return asyncio.run(go())

    return _call


STATEMENT = f"/api/community-sites/{TOWN}/statement"
GOOD = {
    "description": "  Testville Town Board meets the first Monday of each month at Town Hall.  ",
    "links": [
        {"label": "Agendas and minutes", "url": "https://testville.example.org/agendas"}
    ],
}


def _verify(call) -> None:
    assert (
        call("POST", f"/api/community-sites/{TOWN}/claim", user_id=1).json()["status"]
        == "verified"
    )


def test_sign_in_is_required(call) -> None:
    assert call("PUT", STATEMENT, body=GOOD).status_code == 401


def test_only_a_verified_claim_can_write(call, db_session) -> None:
    assert (
        call("PUT", STATEMENT, user_id=1, body=GOOD).status_code == 403
    )  # no claim yet
    call(
        "POST", f"/api/community-sites/{TOWN}/claim", user_id=2
    )  # pending (not an official's address)
    assert call("PUT", STATEMENT, user_id=2, body=GOOD).status_code == 403
    assert db_session.query(CommunitySiteStatement).count() == 0


def test_a_verified_claimant_sets_from_government(call, db_session) -> None:
    _verify(call)
    r = call("PUT", STATEMENT, user_id=1, body=GOOD)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["government_name"] == "Testville"
    assert (
        body["description"]
        == "Testville Town Board meets the first Monday of each month at Town Hall."
    )
    assert body["links"] == GOOD["links"]
    # The statement carries no email, hash or user.
    assert "testville.zz.us" not in r.text.lower() and "user_id" not in body
    row = db_session.query(CommunitySiteStatement).one()
    assert row.jurisdiction_id == TOWN and row.community_site_claim_id == 1


def test_a_second_save_replaces_and_an_empty_one_removes(call, db_session) -> None:
    _verify(call)
    call("PUT", STATEMENT, user_id=1, body=GOOD)
    call(
        "PUT",
        STATEMENT,
        user_id=1,
        body={"description": "Office hours Tuesday.", "links": []},
    )
    row = db_session.query(CommunitySiteStatement).one()
    assert row.description == "Office hours Tuesday." and row.links == []
    r = call("PUT", STATEMENT, user_id=1, body={"description": "   ", "links": []})
    assert r.status_code == 200 and r.json() is None
    assert db_session.query(CommunitySiteStatement).count() == 0


@pytest.mark.parametrize(
    "links",
    [
        [{"label": "x", "url": "http://testville.example.org"}],  # not https
        [{"label": "x", "url": "javascript:alert(1)"}],
        [{"label": "x", "url": "https://town.example.org@evil.example.com/"}],  # userinfo hides the real host
        [{"label": "", "url": "https://testville.example.org"}],
        [{"label": "x", "url": f"https://e.org/{i}"} for i in range(6)],  # more than 5
    ],
)
def test_bad_links_are_refused(call, links) -> None:
    _verify(call)
    assert (
        call(
            "PUT", STATEMENT, user_id=1, body={"description": "ok", "links": links}
        ).status_code
        == 422
    )


def test_a_long_description_is_refused(call) -> None:
    _verify(call)
    assert (
        call("PUT", STATEMENT, user_id=1, body={"description": "x" * 401}).status_code
        == 422
    )


def test_a_community_or_taken_down_page_takes_no_statement(call) -> None:
    assert (
        call(
            "PUT", f"/api/community-sites/{GROUP}/statement", user_id=1, body=GOOD
        ).status_code
        == 409
    )
    assert (
        call(
            "PUT", f"/api/community-sites/{GONE}/statement", user_id=1, body=GOOD
        ).status_code
        == 410
    )


def test_the_page_shows_it_only_while_the_claim_is_verified() -> None:
    row = {
        "description": "Hello.",
        "links": '[{"label": "Minutes", "url": "https://t.example.org/m"}]',
        "updated_at": None,
    }
    st = cs.statement_from_row(row, "Testville")
    assert (
        st is not None
        and st.government_name == "Testville"
        and st.links[0].label == "Minutes"
    )
    # The SQL joins the claim and keeps only a verified one, so rejecting the claim hides the statement.
    assert "c.status = 'verified'" in cs._STATEMENT_SQL
    # Nothing to show, and a stored link that no longer validates is dropped rather than shown.
    assert cs.statement_from_row({"description": " ", "links": "[]"}, "T") is None
    bad = cs.statement_from_row(
        {"description": "d", "links": '[{"label": "x", "url": "http://a.b"}]'}, "T"
    )
    assert bad is not None and bad.links == []


def test_the_detail_route_survives_a_missing_table() -> None:
    class Broken:
        async def fetchrow(self, sql: str, *args: Any):
            raise RuntimeError('relation "community_site_statement" does not exist')

    assert asyncio.run(cs._government_statement(Broken(), TOWN, "Testville")) is None


def test_registered_and_runtime_owned() -> None:
    from hosting.neon.sync_public_to_neon import RUNTIME_OWNED

    from api.data_version import RUNTIME_WRITTEN_TABLES
    from api.main import app

    paths = {getattr(r, "path", "") for r in app.routes}
    assert "/api/community-sites/{jurisdiction_id}/statement" in paths
    assert (
        "community_site_statement" in RUNTIME_OWNED
        and "community_site_statement" in RUNTIME_WRITTEN_TABLES
    )
