"""#1064: a resident claims, corrects, hides or removes their quoted comment.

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
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import CreateTable

from api.auth import create_access_token
from api.database import get_db
from api.models import SpeakerClaim, User
from api.routes import speaker_claims

PUBLIC_ID = "5f2b0c1e9a7d4c3b8e6f0a1b2c3d4e5f"
MEETING_ID = "yt-abc123:seg-0042"
PASSAGE_ID = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"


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
    session.add_all([User(user_id=1, email="one@example.com"), User(user_id=2, email="two@example.com")])
    session.commit()
    yield session
    session.close()


@pytest.fixture()
def call(monkeypatch, db_session):
    conn = _Conn({PUBLIC_ID: "public_comment", MEETING_ID: "meeting_comment", PASSAGE_ID: "passage_speaker"})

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


def _url(cid: str = PUBLIC_ID) -> str:
    return f"/api/people/comments/{cid}/claim"


CLAIM = {
    "requested_action": "claim",
    "confirms_meeting": True,
    "gist": "I asked the council to study the water use first.",
    "display_name": "Riverside Neighbors Association",
}


def test_every_route_needs_a_signed_in_user(call) -> None:
    assert call("POST", _url(), json=CLAIM).status_code == 401
    assert call("GET", _url()).status_code == 401
    assert call("DELETE", "/api/people/comments/claims/1").status_code == 401


def test_a_claim_is_stored_pending_with_what_the_person_typed(call, db_session) -> None:
    resp = call("POST", _url(), user_id=1, json=CLAIM)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["status"] == "pending" and body["requested_action"] == "claim"
    assert body["public_comment_id"] == PUBLIC_ID
    # Nothing typed is echoed back.
    assert set(body) == {"speaker_claim_id", "public_comment_id", "requested_action", "status", "created_at"}
    row = db_session.query(SpeakerClaim).one()
    assert row.user_id == 1 and row.comment_source == "public_comment" and row.confirms_meeting is True
    assert row.display_name == "Riverside Neighbors Association" and row.gist.startswith("I asked")


def test_a_passage_speaker_id_is_stored_as_passage_speaker(call, db_session) -> None:
    resp = call("POST", _url(PASSAGE_ID), user_id=1, json={"requested_action": "hide"})
    assert resp.status_code == 201, resp.text
    row = db_session.query(SpeakerClaim).one()
    assert row.comment_source == "passage_speaker" and row.public_comment_id == PASSAGE_ID
    assert row.requested_action == "hide" and row.status == "pending"
    assert "meeting_passage_speaker_id" in speaker_claims._PASSAGE_SPEAKER_SQL
    assert "meeting_speaker_intro_id" in speaker_claims._PASSAGE_SPEAKER_SQL


def test_a_data_center_quote_id_is_a_meeting_comment(call, db_session) -> None:
    resp = call("POST", _url(MEETING_ID), user_id=1, json={"requested_action": "hide"})
    assert resp.status_code == 201, resp.text
    assert db_session.query(SpeakerClaim).one().comment_source == "meeting_comment"


def test_unknown_comment_is_404(call, db_session) -> None:
    assert call("POST", _url("not-a-comment"), user_id=1, json=CLAIM).status_code == 404
    assert db_session.query(SpeakerClaim).count() == 0


@pytest.mark.parametrize(
    "body",
    [
        {**CLAIM, "confirms_meeting": False},  # a claim must confirm the meeting
        {**CLAIM, "gist": "   "},  # and give the gist
        {k: v for k, v in CLAIM.items() if k != "display_name"},  # and a name to show
        {"requested_action": "correct", "confirms_meeting": True, "gist": "I spoke about traffic."},  # nothing to fix
        {"requested_action": "feedback"},  # feedback needs a note
        {"requested_action": "hide", "display_name": "Jane Doe"},  # hide takes no name
        {"requested_action": "delete-everything"},
        {**CLAIM, "gist": "x" * 2001},
    ],
)
def test_bad_requests_are_refused(call, db_session, body) -> None:
    assert call("POST", _url(), user_id=1, json=body).status_code == 422
    assert db_session.query(SpeakerClaim).count() == 0


@pytest.mark.parametrize("action", ["hide", "remove"])
def test_hide_and_remove_need_no_verification(call, action) -> None:
    # A removal is honoured even without full verification when the risk is plausible; a moderator decides.
    resp = call("POST", _url(), user_id=1, json={"requested_action": action})
    assert resp.status_code == 201 and resp.json()["status"] == "pending"


def test_correct_and_feedback(call) -> None:
    correct = {"requested_action": "correct", "confirms_meeting": True, "gist": "I spoke about traffic.",
               "note": "That quote was the speaker before me."}
    assert call("POST", _url(), user_id=1, json=correct).status_code == 201
    assert call("POST", _url(), user_id=1, json={"requested_action": "feedback", "note": "Thanks"}).status_code == 201


def test_a_user_sees_only_their_own_requests(call) -> None:
    call("POST", _url(), user_id=1, json=CLAIM)
    call("POST", _url(), user_id=2, json={"requested_action": "remove"})
    mine = call("GET", _url(), user_id=1).json()
    assert [c["requested_action"] for c in mine] == ["claim"]
    theirs = call("GET", _url(), user_id=2).json()
    assert [c["requested_action"] for c in theirs] == ["remove"]


def test_a_user_deletes_their_own_request_and_no_one_elses(call, db_session) -> None:
    cid = call("POST", _url(), user_id=1, json=CLAIM).json()["speaker_claim_id"]
    assert call("DELETE", f"/api/people/comments/claims/{cid}", user_id=2).status_code == 404
    assert db_session.query(SpeakerClaim).count() == 1
    assert call("DELETE", f"/api/people/comments/claims/{cid}", user_id=1).status_code == 204
    assert db_session.query(SpeakerClaim).count() == 0
    assert call("DELETE", f"/api/people/comments/claims/{cid}", user_id=1).status_code == 404


def test_open_requests_per_comment_are_capped(call, monkeypatch) -> None:
    monkeypatch.setattr(speaker_claims, "MAX_OPEN_PER_COMMENT", 2)
    for _ in range(2):
        assert call("POST", _url(), user_id=1, json={"requested_action": "hide"}).status_code == 201
    assert call("POST", _url(), user_id=1, json={"requested_action": "hide"}).status_code == 429
    assert call("POST", _url(), user_id=2, json={"requested_action": "hide"}).status_code == 201


def test_open_requests_per_user_are_capped(call, monkeypatch) -> None:
    monkeypatch.setattr(speaker_claims, "MAX_OPEN_PER_USER", 2)
    assert call("POST", _url(PUBLIC_ID), user_id=1, json={"requested_action": "hide"}).status_code == 201
    assert call("POST", _url(MEETING_ID), user_id=1, json={"requested_action": "hide"}).status_code == 201
    assert call("POST", _url(PUBLIC_ID), user_id=1, json={"requested_action": "remove"}).status_code == 429


def test_postgres_ddl_has_the_contract() -> None:
    ddl = str(CreateTable(SpeakerClaim.__table__).compile(dialect=postgresql.dialect()))
    assert "PRIMARY KEY (speaker_claim_id)" in ddl
    assert 'FOREIGN KEY(user_id) REFERENCES "user" (user_id) ON DELETE CASCADE' in ddl
    assert "requested_action IN ('claim', 'correct', 'hide', 'remove', 'feedback')" in ddl
    assert "status IN ('pending', 'approved', 'rejected')" in ddl


def test_registered_and_runtime_owned() -> None:
    from hosting.neon.sync_public_to_neon import RUNTIME_OWNED

    from api.app import app as full_app
    from api.data_version import RUNTIME_WRITTEN_TABLES
    from api.main import app as main_app

    for a in (main_app, full_app):
        paths = {getattr(r, "path", "") for r in a.routes}
        assert "/api/people/comments/{public_comment_id}/claim" in paths
        assert "/api/people/comments/claims/{speaker_claim_id}" in paths
    assert "speaker_claim" in RUNTIME_OWNED and "speaker_claim" in RUNTIME_WRITTEN_TABLES
