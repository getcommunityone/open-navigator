"""Offline tests for api.routes.social idempotency, rollback, and validation."""
from __future__ import annotations

from contextlib import asynccontextmanager
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy.exc import IntegrityError, OperationalError

from api.auth import get_current_user
from api.database import get_db
from api.routes import social


class _FakeQuery:
    def __init__(self, first_result=None, count_result: int = 0) -> None:
        self._first = first_result
        self._count = count_result

    def filter(self, *_args, **_kwargs):
        return self

    def first(self):
        return self._first

    def count(self) -> int:
        return self._count


class _FakeSession:
    def __init__(
        self,
        *,
        user_exists: bool = True,
        existing_follow=None,
        follower_count: int = 1,
        commit_error: Exception | None = None,
    ) -> None:
        self._user_exists = user_exists
        self._existing_follow = existing_follow
        self._follower_count = follower_count
        self._commit_error = commit_error
        self.added = []
        self.deleted = []
        self.rolled_back = False
        self.committed = False

    def query(self, model):
        # Counts query a column (SocialFollow.id, #3576), which has no __name__.
        if getattr(model, "__name__", "") == "User":
            return _FakeQuery(first_result=SimpleNamespace(user_id=2) if self._user_exists else None)
        return _FakeQuery(first_result=self._existing_follow, count_result=self._follower_count)

    def add(self, obj):
        self.added.append(obj)

    def delete(self, obj):
        self.deleted.append(obj)

    def commit(self):
        if self._commit_error is not None:
            raise self._commit_error
        self.committed = True

    def rollback(self):
        self.rolled_back = True


def _make_app(fake_db: _FakeSession, current_user_id: int = 1) -> FastAPI:
    app = FastAPI()
    app.include_router(social.router, prefix="/api")
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(user_id=current_user_id)

    def _override_db():
        yield fake_db

    app.dependency_overrides[get_db] = _override_db
    return app


@asynccontextmanager
async def _client(app: FastAPI):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        yield client


@pytest.mark.asyncio
async def test_follow_user_self_rejected_with_400():
    app = _make_app(_FakeSession(), current_user_id=7)
    async with _client(app) as client:
        resp = await client.post("/api/social/follow/user/7")
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_follow_user_missing_target_returns_404():
    app = _make_app(_FakeSession(user_exists=False), current_user_id=1)
    async with _client(app) as client:
        resp = await client.post("/api/social/follow/user/99")
    assert resp.status_code == 404


class _PgError(Exception):
    """Stand-in for a psycopg2 error carrying a SQLSTATE code."""

    def __init__(self, pgcode: str, message: str = ""):
        super().__init__(message)
        self.pgcode = pgcode


@pytest.mark.asyncio
async def test_follow_user_integrity_error_race_rolls_back_and_is_idempotent():
    db = _FakeSession(
        commit_error=IntegrityError("insert", {}, _PgError("23505", "duplicate key value violates unique constraint")),
        follower_count=3,
    )
    app = _make_app(db, current_user_id=1)
    async with _client(app) as client:
        resp = await client.post("/api/social/follow/user/2")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["following"] is True
    assert body["follower_count"] == 3
    assert body["message"] == "Already following this user"
    assert db.rolled_back is True


@pytest.mark.asyncio
async def test_follow_organization_blank_id_returns_400():
    app = _make_app(_FakeSession())
    async with _client(app) as client:
        resp = await client.post("/api/social/follow/organization/%20%20")
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_follow_organization_integrity_error_is_idempotent(monkeypatch):
    monkeypatch.setattr(social, "_mdm_org", lambda _db, oid: {"master_org_id": oid})
    db = _FakeSession(
        commit_error=IntegrityError("insert", {}, _PgError("23505", "duplicate key value violates unique constraint")),
        follower_count=5,
    )
    app = _make_app(db)
    async with _client(app) as client:
        resp = await client.post("/api/social/follow/organization/org-123")
    assert resp.status_code == 200
    assert resp.json()["following"] is True
    assert resp.json()["message"] == "Already following this organization"
    assert db.rolled_back is True


@pytest.mark.asyncio
async def test_follow_tag_db_error_rolls_back_and_returns_500(monkeypatch):
    monkeypatch.setattr(social, "_tag", lambda _db, tid: {"tag_id": tid})
    db = _FakeSession(
        commit_error=OperationalError("insert", {}, Exception("connection lost")),
    )
    app = _make_app(db)
    async with _client(app) as client:
        resp = await client.post("/api/social/follow/tag/ntee|E20")
    assert resp.status_code == 500
    assert db.rolled_back is True


@pytest.mark.asyncio
async def test_unfollow_user_db_error_rolls_back_and_returns_500():
    db = _FakeSession(
        existing_follow=SimpleNamespace(id=10),
        commit_error=OperationalError("delete", {}, Exception("connection lost")),
    )
    app = _make_app(db)
    async with _client(app) as client:
        resp = await client.delete("/api/social/follow/user/2")
    assert resp.status_code == 500
    assert db.rolled_back is True


@pytest.mark.asyncio
async def test_unfollow_tag_blank_id_returns_400():
    app = _make_app(_FakeSession())
    async with _client(app) as client:
        resp = await client.delete("/api/social/follow/tag/%20%20")
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_follow_check_violation_is_an_error_not_already_following(monkeypatch):
    """#1616 review: a CHECK violation means nothing was saved (e.g. tag follows, #1629)."""
    monkeypatch.setattr(social, "_tag", lambda _db, tid: {"tag_id": tid})
    db = _FakeSession(
        commit_error=IntegrityError(
            "insert", {}, _PgError("23514", 'violates check constraint "social_follows_target_type_check"')
        ),
    )
    app = _make_app(db)
    async with _client(app) as client:
        resp = await client.post("/api/social/follow/tag/ntee|E20")
    assert resp.status_code == 500
    assert db.rolled_back is True


def test_is_unique_violation_codes_and_messages():
    def err(orig):
        return IntegrityError("insert", {}, orig)

    assert social._is_unique_violation(err(_PgError("23505"))) is True
    assert social._is_unique_violation(err(_PgError("23514"))) is False
    assert social._is_unique_violation(err(_PgError("23503"))) is False
    assert social._is_unique_violation(err(Exception("UNIQUE constraint failed: social_follows.x"))) is True
    assert social._is_unique_violation(err(Exception("something else"))) is False
