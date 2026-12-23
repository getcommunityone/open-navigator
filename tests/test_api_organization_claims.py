"""Organization claims, domain verification and pending edits (#4316).

The warehouse is a fake asyncpg pool (organization tables); the runtime ORM tables run on in-memory SQLite.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.auth import create_access_token
from api.database import get_db
from api.models import OrganizationClaim, OrganizationProfileEdit, User
from api.routes import organization_claims as oc

ORG = "123456789"
NO_SITE = "987654321"
ON_FACEBOOK = "555555555"


class _Conn:
    def __init__(self, orgs: dict[str, str | None]):
        self.orgs = orgs
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetchval(self, sql: str, *params: Any):
        return params[0] == "mdm_organization"

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if params[0] in self.orgs:
            return [{"website_url": self.orgs[params[0]]}]
        return []


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *_):
        return None


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    for model in (User, OrganizationClaim, OrganizationProfileEdit):
        model.__table__.create(engine)
    session = sessionmaker(bind=engine)()
    session.add_all(
        [
            User(user_id=1, email="Director@Helpinghands.org", is_verified=True),  # matching domain (case differs)
            User(user_id=2, email="someone@gmail.com", is_verified=True),  # shared domain
            User(user_id=3, email="person@other-charity.org", is_verified=True),  # wrong domain
            User(user_id=4, email="director@helpinghands.org", is_verified=False),  # right domain, email not verified
            User(user_id=5, email="someone@facebook.com", is_verified=True),
        ]
    )
    session.commit()
    yield session
    session.close()


@pytest.fixture()
def conn():
    return _Conn({ORG: "https://www.helpinghands.org/about", NO_SITE: None, ON_FACEBOOK: "https://facebook.com/helping"})


@pytest.fixture()
def call(monkeypatch, db_session, conn):
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(oc, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(oc.router, prefix="/api")

    def _db():
        yield db_session

    app.dependency_overrides[get_db] = _db

    def _call(method: str, path: str, user_id: int | None = None, **kw) -> httpx.Response:
        headers = kw.pop("headers", {})
        if user_id is not None:
            headers["Authorization"] = f"Bearer {create_access_token({'sub': str(user_id)})}"

        async def go():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.request(method, path, headers=headers, **kw)

        return asyncio.run(go())

    return _call


def _claim(call, user_id: int, org: str = ORG) -> httpx.Response:
    return call("POST", "/api/organizations/claim", user_id=user_id, json={"master_org_id": org})


def test_email_matches_site_rules() -> None:
    m = oc.email_matches_site
    assert m("a@helpinghands.org", "https://www.helpinghands.org/")
    assert m("a@mail.helpinghands.org", "helpinghands.org")  # a subdomain of the site
    assert not m("a@helpinghands.org", "https://sub.helpinghands.org")  # a parent of the site
    assert not m("a@nothelpinghands.org", "https://helpinghands.org")  # a lookalike suffix
    assert not m("a@gmail.com", "https://gmail.com")  # a shared domain never verifies, even if it matches
    assert not m("a@helpinghands.org", "https://facebook.com/helpinghands")
    assert not m("a@helpinghands.org", None) and not m(None, "https://helpinghands.org")


def test_requires_auth(call) -> None:
    assert call("POST", "/api/organizations/claim", json={"master_org_id": ORG}).status_code == 401
    assert call("GET", "/api/organizations/claim", params={"master_org_id": ORG}).status_code == 401
    assert call("POST", "/api/organizations/claim/1/edits", json={"field": "correction", "new_value": "x"}).status_code == 401


def test_unknown_organization_is_404(call) -> None:
    assert _claim(call, 1, "000000000").status_code == 404


def test_verified_when_email_is_on_the_websites_domain(call, conn) -> None:
    resp = _claim(call, 1)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "verified" and body["verified_via"] == "website_domain"
    # Nothing about the claimant leaks to the client.
    assert "helpinghands.org" not in resp.text.lower().replace("website_domain", "") and "director" not in resp.text.lower()
    assert conn.calls[0][1] == (ORG,)  # the lookup is parameterized
    mine = call("GET", "/api/organizations/claim", user_id=1, params={"master_org_id": ORG})
    assert mine.status_code == 200 and mine.json()["organization_claim_id"] == body["organization_claim_id"]


def test_shared_domain_never_verifies(call) -> None:
    body = _claim(call, 2).json()
    assert body["status"] == "pending" and body["verified_via"] is None
    again = _claim(call, 2).json()  # idempotent: the same row, still pending
    assert again["organization_claim_id"] == body["organization_claim_id"] and again["status"] == "pending"
    assert _claim(call, 5, ON_FACEBOOK).json()["status"] == "pending"


def test_wrong_domain_is_pending(call) -> None:
    assert _claim(call, 3).json()["status"] == "pending"


def test_unverified_sign_in_email_is_pending(call) -> None:
    assert _claim(call, 4).json()["status"] == "pending"


def test_no_website_on_file_is_pending(call) -> None:
    assert _claim(call, 1, NO_SITE).json()["status"] == "pending"


def test_rejected_claim_stays_rejected_and_cannot_edit(call, db_session) -> None:
    cid = _claim(call, 3).json()["organization_claim_id"]
    db_session.get(OrganizationClaim, cid).status = "rejected"
    db_session.commit()
    assert _claim(call, 3).json()["status"] == "rejected"
    resp = call("POST", f"/api/organizations/claim/{cid}/edits", user_id=3, json={"field": "correction", "new_value": "x"})
    assert resp.status_code == 403


def test_get_claim_is_null_when_none(call) -> None:
    resp = call("GET", "/api/organizations/claim", user_id=2, params={"master_org_id": ORG})
    assert resp.status_code == 200 and resp.json() is None


def test_pending_claim_can_ask_for_correction_or_removal_but_not_edit(call) -> None:
    cid = _claim(call, 2).json()["organization_claim_id"]
    url = f"/api/organizations/claim/{cid}/edits"
    for field in ("description", "website_url", "contact"):
        value = "https://example.org" if field == "website_url" else "New value"
        assert call("POST", url, user_id=2, json={"field": field, "new_value": value}).status_code == 403
    for field in ("correction", "removal"):
        resp = call("POST", url, user_id=2, json={"field": field, "new_value": "Please look at this"})
        assert resp.status_code == 201, resp.text
        assert resp.json()["status"] == "pending" and resp.json()["field"] == field


def test_verified_edits_are_stored_pending_and_not_shown(call, db_session) -> None:
    cid = _claim(call, 1).json()["organization_claim_id"]
    url = f"/api/organizations/claim/{cid}/edits"
    for field, value in (
        ("description", "We run a food pantry."),
        ("website_url", "https://www.helpinghands.org/"),
        ("contact", "Front desk, 555-0100"),
    ):
        resp = call("POST", url, user_id=1, json={"field": field, "new_value": value})
        assert resp.status_code == 201, resp.text
        assert resp.json()["status"] == "pending"
    assert db_session.query(OrganizationProfileEdit).filter_by(status="pending").count() == 3
    shown = call("GET", "/api/organizations/claim/from-organization", params={"master_org_id": ORG}).json()
    assert shown == {"master_org_id": ORG, "description": None, "website_url": None, "contact": None}


def test_only_approved_edits_show_from_the_organization(call, db_session) -> None:
    cid = _claim(call, 1).json()["organization_claim_id"]
    url = f"/api/organizations/claim/{cid}/edits"
    old = call("POST", url, user_id=1, json={"field": "description", "new_value": "Old words"}).json()
    new = call("POST", url, user_id=1, json={"field": "description", "new_value": "New words"}).json()
    call("POST", url, user_id=1, json={"field": "contact", "new_value": "Not yet approved"})
    for e in (old, new):
        db_session.get(OrganizationProfileEdit, e["organization_profile_edit_id"]).status = "approved"
    db_session.commit()
    resp = call("GET", "/api/organizations/claim/from-organization", params={"master_org_id": ORG})
    assert resp.status_code == 200
    body = resp.json()
    assert body["description"] == "New words" and body["contact"] is None
    # The public answer names no claimant.
    assert set(body) == {"master_org_id", "description", "website_url", "contact"}


def test_another_users_claim_is_not_found(call) -> None:
    cid = _claim(call, 1).json()["organization_claim_id"]
    resp = call("POST", f"/api/organizations/claim/{cid}/edits", user_id=2, json={"field": "correction", "new_value": "hijack"})
    assert resp.status_code == 404


def test_bad_field_and_non_https_website_rejected(call) -> None:
    cid = _claim(call, 1).json()["organization_claim_id"]
    url = f"/api/organizations/claim/{cid}/edits"
    assert call("POST", url, user_id=1, json={"field": "name", "new_value": "x"}).status_code == 422
    assert call("POST", url, user_id=1, json={"field": "website_url", "new_value": "http://x.org"}).status_code == 422
    assert call("POST", url, user_id=1, json={"field": "description", "new_value": "   "}).status_code == 422
