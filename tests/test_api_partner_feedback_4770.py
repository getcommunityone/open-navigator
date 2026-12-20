"""#4770: partner feedback is stored privately, triaged by a moderator, then filed as a GitHub issue with no PII."""

from __future__ import annotations

import asyncio

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.auth import create_access_token
from api.database import get_admin_db, get_db
from api.models import PartnerFeedback, User
from api.routes import partners


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    for model in (User, PartnerFeedback):
        model.__table__.create(engine)
    session = sessionmaker(bind=engine)()
    session.add_all(
        [
            User(user_id=1, email="researcher@example.edu", full_name="Alice Researcher"),
            User(user_id=2, email="clerk@example.gov", full_name="Bob Clerk"),
            User(user_id=3, email="admin@communityone.org", full_name="Mod User", is_admin=True),
        ]
    )
    session.commit()
    yield session
    session.close()


@pytest.fixture()
def call(db_session, monkeypatch):
    monkeypatch.setenv("ADMIN_EMAILS", "admin@communityone.org")
    app = FastAPI()
    app.include_router(partners.router, prefix="/api")
    app.include_router(partners.admin_router, prefix="/api")

    def _db():
        yield db_session

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_admin_db] = _db

    def _call(method: str, path: str, *, json: dict | None = None, user_id: int | None = None) -> httpx.Response:
        headers = {"Authorization": f"Bearer {create_access_token({'sub': str(user_id)})}"} if user_id else {}

        async def go() -> httpx.Response:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.request(method, path, json=json, headers=headers)

        return asyncio.run(go())

    return _call


def test_partner_feedback_requires_sign_in(call) -> None:
    assert call("POST", "/api/partners/feedback", json={"partner_kind": "researcher", "about_path": "/partners", "body": "Testing feedback message."}).status_code == 401
    assert call("GET", "/api/partners/feedback").status_code == 401


def test_admin_endpoints_require_admin(call) -> None:
    assert call("GET", "/api/admin/partner-feedback").status_code == 401
    assert call("GET", "/api/admin/partner-feedback", user_id=1).status_code == 403
    assert call("POST", "/api/admin/partner-feedback", json={"partner_feedback_id": 1, "decision": "reject"}, user_id=1).status_code == 403


def test_submit_and_list_own_feedback_only(call, db_session) -> None:
    r1 = call(
        "POST",
        "/api/partners/feedback",
        json={"partner_kind": "researcher", "about_path": "/stories/data-centers", "body": "Missing year filter note on the chart."},
        user_id=1,
    )
    assert r1.status_code == 201, r1.text
    b1 = r1.json()
    assert b1["status"] == "received"
    assert b1["github_issue_number"] is None
    assert "user_id" not in b1 and "email" not in b1

    call(
        "POST",
        "/api/partners/feedback",
        json={"partner_kind": "official", "about_path": "/jurisdiction/0177256", "body": "Council roster page lists a former member."},
        user_id=2,
    )

    own1 = call("GET", "/api/partners/feedback", user_id=1).json()
    assert len(own1) == 1 and own1[0]["about_path"] == "/stories/data-centers"
    own2 = call("GET", "/api/partners/feedback", user_id=2).json()
    assert len(own2) == 1 and own2[0]["about_path"] == "/jurisdiction/0177256"


def test_about_path_must_be_relative(call) -> None:
    r = call(
        "POST",
        "/api/partners/feedback",
        json={"partner_kind": "researcher", "about_path": "https://evil.example/x", "body": "Not a relative path."},
        user_id=1,
    )
    assert r.status_code == 422


def test_moderator_queue_omits_pii_and_accept_opens_issue_without_pii(call, monkeypatch) -> None:
    created: list[dict] = []

    async def fake_issue(*, title: str, body: str, labels: list[str]) -> int:
        created.append({"title": title, "body": body, "labels": labels})
        return 9876

    monkeypatch.setattr(partners, "_create_github_issue", fake_issue)

    sub = call(
        "POST",
        "/api/partners/feedback",
        json={"partner_kind": "legislature", "about_path": "/bill/al-hb-1", "body": "Bill status date is one week behind."},
        user_id=1,
    ).json()

    queue = call("GET", "/api/admin/partner-feedback?status=received", user_id=3)
    assert queue.status_code == 200
    items = queue.json()
    assert len(items) == 1
    assert "user_id" not in items[0] and "email" not in items[0] and "alice" not in queue.text.lower()

    accepted = call(
        "POST",
        "/api/admin/partner-feedback",
        json={"partner_feedback_id": sub["partner_feedback_id"], "decision": "accept", "story": "CIV-3.2"},
        user_id=3,
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["status"] == "logged"
    assert accepted.json()["github_issue_number"] == 9876
    assert len(created) == 1
    assert created[0]["labels"] == ["partner-feedback"]
    assert created[0]["body"].startswith("Story: CIV-3.2\n")
    assert "Bill status date is one week behind." in created[0]["body"]
    # Zero partner email or name in the public issue.
    assert "researcher@example.edu" not in created[0]["body"]
    assert "Alice" not in created[0]["body"]

    # Re-accepting is idempotent and does not open a duplicate issue.
    again = call(
        "POST",
        "/api/admin/partner-feedback",
        json={"partner_feedback_id": sub["partner_feedback_id"], "decision": "accept"},
        user_id=3,
    )
    assert again.status_code == 200 and again.json()["github_issue_number"] == 9876
    assert len(created) == 1

    # Marking fixed updates status visible to the partner.
    fixed = call(
        "POST",
        "/api/admin/partner-feedback",
        json={"partner_feedback_id": sub["partner_feedback_id"], "decision": "fix"},
        user_id=3,
    )
    assert fixed.status_code == 200 and fixed.json()["status"] == "fixed"
    own = call("GET", "/api/partners/feedback", user_id=1).json()
    assert own[0]["status"] == "fixed" and own[0]["github_issue_number"] == 9876


def test_moderator_reject_does_not_open_issue(call, monkeypatch) -> None:
    called = False

    async def fail_if_called(**kw) -> int:
        nonlocal called
        called = True
        return 1

    monkeypatch.setattr(partners, "_create_github_issue", fail_if_called)

    sub = call(
        "POST",
        "/api/partners/feedback",
        json={"partner_kind": "official", "about_path": "/partners", "body": "Checking triage reject path here."},
        user_id=2,
    ).json()

    r = call(
        "POST",
        "/api/admin/partner-feedback",
        json={"partner_feedback_id": sub["partner_feedback_id"], "decision": "reject"},
        user_id=3,
    )
    assert r.status_code == 200
    assert r.json()["status"] == "rejected"
    assert r.json()["github_issue_number"] is None
    assert not called


def test_registered_and_runtime_owned() -> None:
    from hosting.neon.sync_public_to_neon import RUNTIME_OWNED

    from api.data_version import RUNTIME_WRITTEN_TABLES
    from api.main import app

    paths = {getattr(r, "path", "") for r in app.routes}
    assert "/api/partners/feedback" in paths
    assert "/api/admin/partner-feedback" in paths
    assert "partner_feedback" in RUNTIME_OWNED
    assert "partner_feedback" in RUNTIME_WRITTEN_TABLES
