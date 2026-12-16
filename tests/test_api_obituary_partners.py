"""#3239: obituary tables, the rights check, and the admin route that creates a partner and shows its key once."""

from __future__ import annotations

import asyncio
import uuid
from datetime import date

import httpx
import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import CreateTable

from api.auth import require_admin
from api.database import get_db
from api.main import app
from api.models import Obituary, ObituaryPartner, User
from api.routes.obituary_partners import KEY_PREFIX, hash_api_key


class TestClient:
    """Sync client over httpx.ASGITransport (starlette's TestClient breaks on httpx 0.28)."""

    __test__ = False

    def __init__(self, asgi_app):
        self._app = asgi_app

    def post(self, url: str, **kwargs) -> httpx.Response:
        async def go() -> httpx.Response:
            transport = httpx.ASGITransport(app=self._app)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://testserver"
            ) as c:
                return await c.post(url, **kwargs)

        return asyncio.run(go())


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    ObituaryPartner.__table__.create(engine)
    Obituary.__table__.create(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


@pytest.fixture()
def client(db_session):
    def _db():
        yield db_session

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[require_admin] = lambda: User(
        user_id=1, email="admin@example.com", is_admin=True
    )
    yield TestClient(app)
    app.dependency_overrides.clear()


def _notice(**kw) -> Obituary:
    base = {
        "slug": f"test-person-{uuid.uuid4().hex[:6]}",
        "full_name": "Test Person",
        "death_date": date(2026, 12, 1),
        "submitted_text": "private submitted text",
        "obituary_text": "served text",
        "rights_confirmed": True,
    }
    base.update(kw)
    return Obituary(**base)


def test_a_notice_without_rights_confirmed_is_never_saved(db_session) -> None:
    db_session.add(_notice(rights_confirmed=False))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
    db_session.add(_notice())
    db_session.commit()
    saved = db_session.query(Obituary).one()
    assert saved.status == "pending_review" and saved.license_type == "CC-BY-4.0"


@pytest.mark.parametrize(
    "bad",
    [
        {"license_type": "all-rights-reserved"},
        {"status": "live"},
        {"photo_url": "http://example.com/a.jpg"},
    ],
)
def test_licence_status_and_photo_checks(db_session, bad) -> None:
    db_session.add(_notice(**bad))
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_postgres_ddl_has_the_contract_constraints() -> None:
    ddl = str(CreateTable(Obituary.__table__).compile(dialect=postgresql.dialect()))
    assert (
        "CONSTRAINT ck_obituary_rights_confirmed CHECK (rights_confirmed = true)" in ddl
    )
    assert "CHECK (license_type IN ('CC0', 'CC-BY-4.0'))" in ddl
    assert "service_details JSONB" in ddl and "id UUID NOT NULL" in ddl
    assert (
        "FOREIGN KEY(source_partner_id) REFERENCES obituary_partner (partner_id)" in ddl
    )
    partner = str(
        CreateTable(ObituaryPartner.__table__).compile(dialect=postgresql.dialect())
    )
    assert "UNIQUE (api_key_hash)" in partner


def test_the_place_index_exists(db_session) -> None:
    idx = {
        i["name"]: i["column_names"]
        for i in inspect(db_session.get_bind()).get_indexes("obituary")
    }
    assert idx["ix_obituary_place"] == ["state_code", "city"]


def test_admin_creates_a_partner_and_sees_the_key_once(client, db_session) -> None:
    resp = client.post(
        "/api/admin/obituary-partners",
        json={
            "name": "  Test   Funeral Home ",
            "website_url": "https://example.com",
            "city": "Testville",
            "state_code": "al",
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert set(body) == {"partner_id", "api_key"} and body["api_key"].startswith(
        KEY_PREFIX
    )
    partner = db_session.query(ObituaryPartner).one()
    assert str(partner.partner_id) == body["partner_id"]
    assert (
        partner.name == "Test Funeral Home"
        and partner.state_code == "AL"
        and partner.state == "Alabama"
    )
    assert partner.verified is False
    assert (
        partner.api_key_hash == hash_api_key(body["api_key"])
        and body["api_key"] not in partner.api_key_hash
    )


def test_admin_route_rejects_bad_input(client) -> None:
    assert (
        client.post("/api/admin/obituary-partners", json={"name": ""}).status_code
        == 422
    )
    assert (
        client.post(
            "/api/admin/obituary-partners", json={"name": "X", "state_code": "ZZ"}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/admin/obituary-partners", json={"name": "X", "website_url": "ftp://x"}
        ).status_code
        == 422
    )


def test_admin_route_needs_an_admin() -> None:
    app.dependency_overrides.clear()
    resp = TestClient(app).post("/api/admin/obituary-partners", json={"name": "X"})
    assert resp.status_code in (401, 403)


def test_obituary_tables_are_runtime_owned() -> None:
    from hosting.neon.sync_public_to_neon import RUNTIME_OWNED

    from api.data_version import RUNTIME_WRITTEN_TABLES

    for t in ("obituary", "obituary_partner"):
        assert t in RUNTIME_OWNED and t in RUNTIME_WRITTEN_TABLES
