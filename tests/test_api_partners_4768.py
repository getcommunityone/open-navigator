"""#4768: partner data-access API keys (POST /api/partners/api-key)."""

from __future__ import annotations

import asyncio

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.auth import create_access_token
from api.database import get_db
from api.models import PartnerApiKey, User
from api.routes import partners
from api.routes.obituary_partners import hash_api_key


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    for model in (User, PartnerApiKey):
        model.__table__.create(engine)
    session = sessionmaker(bind=engine)()
    session.add_all([User(user_id=1, email="researcher@example.edu"), User(user_id=2, email="clerk@example.gov")])
    session.commit()
    yield session
    session.close()


@pytest.fixture()
def call(db_session):
    app = FastAPI()
    app.include_router(partners.router, prefix="/api")

    def _db():
        yield db_session

    app.dependency_overrides[get_db] = _db

    def _call(method: str, path: str, *, json: dict | None = None, user_id: int | None = None) -> httpx.Response:
        headers = {"Authorization": f"Bearer {create_access_token({'sub': str(user_id)})}"} if user_id else {}

        async def go() -> httpx.Response:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.request(method, path, json=json, headers=headers)

        return asyncio.run(go())

    return _call


def test_sign_in_is_required(call, db_session) -> None:
    r = call("POST", "/api/partners/api-key", json={"partner_kind": "researcher"})
    assert r.status_code == 401
    assert db_session.query(PartnerApiKey).count() == 0


def test_invalid_partner_kind_rejected(call, db_session) -> None:
    r = call("POST", "/api/partners/api-key", json={"partner_kind": "advocacy"}, user_id=1)
    assert r.status_code == 422
    assert db_session.query(PartnerApiKey).count() == 0


@pytest.mark.parametrize("kind", ["researcher", "official", "legislature"])
def test_creates_key_once_and_stores_only_hash(call, db_session, kind: str) -> None:
    r = call("POST", "/api/partners/api-key", json={"partner_kind": kind}, user_id=1)
    assert r.status_code == 201, r.text
    body = r.json()
    assert set(body) == {"partner_api_key_id", "api_key"}
    assert body["api_key"].startswith(partners.KEY_PREFIX)

    stored = db_session.query(PartnerApiKey).filter_by(partner_api_key_id=body["partner_api_key_id"]).one()
    assert stored.user_id == 1
    assert stored.partner_kind == kind
    assert stored.revoked_at is None
    assert stored.created_at is not None
    # Only the SHA-256 hash is stored, never the raw key.
    assert stored.api_key_hash == hash_api_key(body["api_key"])
    assert stored.api_key_hash != body["api_key"]
    assert body["api_key"] not in stored.api_key_hash


def test_model_check_and_columns() -> None:
    cols = set(PartnerApiKey.__table__.columns.keys())
    assert cols == {"partner_api_key_id", "user_id", "partner_kind", "api_key_hash", "created_at", "revoked_at"}
    assert PartnerApiKey.__tablename__ == "partner_api_key"


def test_registered_and_runtime_owned() -> None:
    from hosting.neon.sync_public_to_neon import RUNTIME_OWNED

    from api.data_version import RUNTIME_WRITTEN_TABLES
    from api.main import app

    paths = {getattr(r, "path", "") for r in app.routes}
    assert "/api/partners/api-key" in paths
    assert "partner_api_key" in RUNTIME_OWNED
    assert "partner_api_key" in RUNTIME_WRITTEN_TABLES
