"""#1064: a moderator lists speaker claims and approves or rejects them (admin only).

The warehouse is a fake asyncpg pool (the comment lookup); the runtime table runs on in-memory SQLite. Auth goes
through the real ``require_auth`` with a JWT from ``create_access_token``.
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
from api.models import SpeakerClaim, User
from api.routes import speaker_claims

PUBLIC_ID = "5f2b0c1e9a7d4c3b8e6f0a1b2c3d4e5f"
MEETING_ID = "yt-abc123:seg-0042"
PASSAGE_ID = "mps-0001"


class _Conn:
    def __init__(self, comments: dict[str, str]):
        self.comments = comments

    async def fetch(self, sql: str, *params: Any):
        source = self.comments.get(params[0])
        return [{"source": source}] if source else []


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
    for model in (User, SpeakerClaim):
        model.__table__.create(engine)
    session = sessionmaker(bind=engine)()
    session.add_all([
        User(user_id=1, email="one@example.com"),
        User(user_id=2, email="two@example.com"),
        User(user_id=9, email="mod@example.com", is_admin=True),
    ])
    session.commit()
    yield session
    session.close()


@pytest.fixture()
def call(monkeypatch, db_session):
    conn = _Conn({PUBLIC_ID: "public_comment", MEETING_ID: "meeting_comment"})

    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(speaker_claims, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(speaker_claims.router, prefix="/api")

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


ADMIN = 9


@pytest.fixture(autouse=True)
def _admins(monkeypatch):
    monkeypatch.setenv("ADMIN_EMAILS", "mod@example.com")


def _ask(call, action: dict) -> int:
    resp = call("POST", f"/api/people/comments/{PUBLIC_ID}/claim", user_id=1, json=action)
    assert resp.status_code == 201, resp.text
    return resp.json()["speaker_claim_id"]


HIDE = {"requested_action": "hide"}
CLAIM = {
    "requested_action": "claim",
    "confirms_meeting": True,
    "gist": "I asked the council to study the water use first.",
    "display_name": "Riverside Neighbors Association",
}


def test_review_routes_need_an_admin(call) -> None:
    cid = _ask(call, HIDE)
    assert call("GET", "/api/people/comments/claims").status_code == 401
    assert call("GET", "/api/people/comments/claims", user_id=1).status_code == 403
    review = f"/api/people/comments/claims/{cid}/review"
    assert call("POST", review, json={"decision": "approve"}).status_code == 401
    assert call("POST", review, user_id=1, json={"decision": "approve"}).status_code == 403


def test_admin_flag_without_the_allowlist_is_refused(call, monkeypatch) -> None:
    monkeypatch.setenv("ADMIN_EMAILS", "")
    assert call("GET", "/api/people/comments/claims", user_id=ADMIN).status_code == 403


def test_queue_lists_pending_oldest_first_with_what_was_typed_and_no_account(call) -> None:
    first = _ask(call, CLAIM)
    second = _ask(call, HIDE)
    resp = call("GET", "/api/people/comments/claims", user_id=ADMIN)
    assert resp.status_code == 200, resp.text
    rows = resp.json()
    assert [r["speaker_claim_id"] for r in rows] == [first, second]
    assert rows[0]["gist"].startswith("I asked") and rows[0]["display_name"] == "Riverside Neighbors Association"
    assert rows[0]["comment_source"] == "public_comment" and rows[0]["confirms_meeting"] is True
    assert rows[0]["reviewed_at"] is None
    for r in rows:
        assert "user_id" not in r and "email" not in r


def test_approve_sets_status_and_reviewed_at_and_leaves_the_queue(call, db_session) -> None:
    cid = _ask(call, HIDE)
    resp = call("POST", f"/api/people/comments/claims/{cid}/review", user_id=ADMIN, json={"decision": "approve"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "approved" and resp.json()["reviewed_at"]
    row = db_session.get(SpeakerClaim, cid)
    assert row.status == "approved" and row.reviewed_at is not None
    assert call("GET", "/api/people/comments/claims", user_id=ADMIN).json() == []
    approved = call("GET", "/api/people/comments/claims?status=approved", user_id=ADMIN).json()
    assert [r["speaker_claim_id"] for r in approved] == [cid]


def test_an_approved_hide_is_what_serving_reads(call, db_session) -> None:
    cid = _ask(call, HIDE)
    call("POST", f"/api/people/comments/claims/{cid}/review", user_id=ADMIN, json={"decision": "approve"})
    assert speaker_claims.approved_hide_remove([PUBLIC_ID], session_factory=lambda: _NoClose(db_session)) == {
        PUBLIC_ID: "hide"
    }


def test_reject_and_change_of_mind(call, db_session) -> None:
    cid = _ask(call, HIDE)
    review = f"/api/people/comments/claims/{cid}/review"
    assert call("POST", review, user_id=ADMIN, json={"decision": "reject"}).json()["status"] == "rejected"
    stamped = db_session.get(SpeakerClaim, cid).reviewed_at
    # The same decision again changes nothing.
    assert call("POST", review, user_id=ADMIN, json={"decision": "reject"}).json()["status"] == "rejected"
    assert db_session.get(SpeakerClaim, cid).reviewed_at == stamped
    assert call("POST", review, user_id=ADMIN, json={"decision": "approve"}).json()["status"] == "approved"


def test_a_passage_speaker_request_is_listed_and_reviewed(call, db_session) -> None:
    """#4299: a self-introduction request must not 500 the moderator list or its review."""
    row = SpeakerClaim(
        public_comment_id=PASSAGE_ID,
        comment_source="passage_speaker",
        user_id=1,
        requested_action="hide",
        status="pending",
        confirms_meeting=False,
    )
    db_session.add(row)
    db_session.commit()

    listed = call("GET", "/api/people/comments/claims", user_id=ADMIN)
    assert listed.status_code == 200, listed.text
    assert listed.json()[0]["comment_source"] == "passage_speaker"
    assert listed.json()[0]["public_comment_id"] == PASSAGE_ID

    reviewed = call(
        "POST",
        f"/api/people/comments/claims/{row.speaker_claim_id}/review",
        user_id=ADMIN,
        json={"decision": "approve"},
    )
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["comment_source"] == "passage_speaker"
    assert reviewed.json()["status"] == "approved"


def test_an_approved_hide_stays_once_the_account_is_gone(call, db_session) -> None:
    """#4294: the person deleted their account and can't ask again. A request still waiting can be decided."""
    approved, waiting = _ask(call, HIDE), _ask(call, {"requested_action": "remove"})
    review = "/api/people/comments/claims/{}/review"
    call("POST", review.format(approved), user_id=ADMIN, json={"decision": "approve"})
    for cid in (approved, waiting):
        db_session.get(SpeakerClaim, cid).user_id = None
    db_session.commit()

    assert call("POST", review.format(approved), user_id=ADMIN, json={"decision": "reject"}).status_code == 409
    assert db_session.get(SpeakerClaim, approved).status == "approved"
    assert call("POST", review.format(waiting), user_id=ADMIN, json={"decision": "reject"}).json()["status"] == "rejected"


def test_unknown_request_and_bad_decision(call) -> None:
    assert call(
        "POST", "/api/people/comments/claims/999/review", user_id=ADMIN, json={"decision": "approve"}
    ).status_code == 404
    cid = _ask(call, HIDE)
    assert call(
        "POST", f"/api/people/comments/claims/{cid}/review", user_id=ADMIN, json={"decision": "maybe"}
    ).status_code == 422
    assert call("GET", "/api/people/comments/claims?status=open", user_id=ADMIN).status_code == 422


class _NoClose:
    """The test's one SQLite session as a context manager that doesn't close it."""

    def __init__(self, session):
        self.session = session

    def __enter__(self):
        return self.session

    def __exit__(self, *_):
        return None
