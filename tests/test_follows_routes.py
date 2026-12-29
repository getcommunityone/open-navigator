"""#3569: follow, unfollow, list and count places, leaders and topics (api/routes/follows.py).

Offline: the follow rows live in an in-memory SQLite copy of ``user`` and ``social_follows`` (the ORM models), and the
served-target lookup (``_labels``, which reads the jurisdictions and person_government marts) is replaced with a fixed
set of synthetic targets. The Postgres CHECK and the real lookups are covered by tests/db/test_follows_db.py.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.auth import get_current_user
from api.database import get_db
from api.models import Base, EmailUnsubscribeEvent, SocialFollow, User
from api.routes import follows

# Synthetic targets (not real places or people).
SERVED = {
    "place": {
        "test_place_al": "Testville",
        # A district whose id reads like a town's: a third of the real ones do (#5524).
        "test_public_schools_0100030": "Test Public Schools",
    },
    "leader": {"ocd-person/test-0001": "Pat T."},
    "topic": {"data-centers": "Data centers"},
}
PLACE_TYPES = {
    "test_place_al": "town",
    "test_public_schools_0100030": "school_district",
}


@pytest.fixture()
def session(monkeypatch):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(
        engine,
        tables=[
            User.__table__,
            SocialFollow.__table__,
            EmailUnsubscribeEvent.__table__,
        ],
    )
    db = sessionmaker(bind=engine)()
    db.add_all(
        [
            User(user_id=1, email="reader-1@example.test"),
            User(user_id=2, email="reader-2@example.test"),
        ]
    )
    db.commit()

    def fake_labels(_db, target_type, ids):
        return {i: SERVED[target_type][i] for i in ids if i in SERVED[target_type]}

    monkeypatch.setattr(follows, "_labels", fake_labels)
    monkeypatch.setattr(
        follows,
        "_place_types",
        lambda _db, ids: {i: PLACE_TYPES[i] for i in ids if i in PLACE_TYPES},
    )
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


def _app(db, user_id: int | None = 1) -> FastAPI:
    app = FastAPI()
    app.include_router(follows.router, prefix="/api")

    def _db():
        yield db

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_user] = (
        (lambda: SimpleNamespace(user_id=user_id))
        if user_id is not None
        else (lambda: None)
    )
    return app


@asynccontextmanager
async def _client(app: FastAPI):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        yield client


def _rows(db) -> list[tuple]:
    db.expire_all()
    return sorted(
        (f.follower_id, f.target_type, f.target_uid, f.target_id)
        for f in db.query(SocialFollow).all()
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "target_type,target_id",
    [
        ("place", "test_place_al"),
        ("leader", "ocd-person/test-0001"),
        ("topic", "data-centers"),
    ],
)
async def test_follow_stores_one_row_and_answers_the_real_count(
    session, target_type, target_id
) -> None:
    async with _client(_app(session)) as client:
        r = await client.post(
            "/api/follows", json={"target_type": target_type, "target_id": target_id}
        )
    assert r.status_code == 200, r.text
    assert r.headers["cache-control"] == "no-store"
    assert r.json() == {
        "target_type": target_type,
        "target_id": target_id,
        "following": True,
        "follower_count": 1,
        "created": True,
        # #3577: a new place follow turns its weekly email on; #3578: a new topic follow turns its alerts on.
        "weekly_email": target_type == "place",
        "topic_alerts": target_type == "topic",
    }
    assert _rows(session) == [(1, target_type, target_id, None)]


@pytest.mark.asyncio
async def test_following_twice_keeps_one_row_and_is_not_created_again(session) -> None:
    body = {"target_type": "place", "target_id": "test_place_al"}
    async with _client(_app(session)) as client:
        first = await client.post("/api/follows", json=body)
        again = await client.post("/api/follows", json=body)
    assert first.json()["created"] is True
    assert again.status_code == 200
    assert again.json()["created"] is False and again.json()["following"] is True
    assert again.json()["follower_count"] == 1
    assert len(_rows(session)) == 1


@pytest.mark.asyncio
async def test_unfollow_deletes_the_row_and_is_safe_to_repeat(session) -> None:
    params = {"target_type": "leader", "target_id": "ocd-person/test-0001"}
    async with _client(_app(session)) as client:
        await client.post("/api/follows", json=params)
        gone = await client.delete("/api/follows", params=params)
        again = await client.delete("/api/follows", params=params)
    assert gone.status_code == 200 and gone.headers["cache-control"] == "no-store"
    assert gone.json() == {
        **params,
        "following": False,
        "follower_count": 0,
        "created": False,
        "weekly_email": False,
        "topic_alerts": False,
    }
    assert again.status_code == 200 and again.json()["following"] is False
    assert _rows(session) == []


@pytest.mark.asyncio
async def test_unfollow_removes_only_the_readers_own_follow(session) -> None:
    body = {"target_type": "topic", "target_id": "data-centers"}
    async with (
        _client(_app(session, user_id=1)) as c1,
        _client(_app(session, user_id=2)) as c2,
    ):
        await c1.post("/api/follows", json=body)
        both = await c2.post("/api/follows", json=body)
        assert both.json()["follower_count"] == 2
        left = await c2.delete("/api/follows", params=body)
    assert left.json()["follower_count"] == 1
    assert _rows(session) == [(1, "topic", "data-centers", None)]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method,path,kwargs",
    [
        (
            "POST",
            "/api/follows",
            {"json": {"target_type": "place", "target_id": "test_place_al"}},
        ),
        (
            "DELETE",
            "/api/follows",
            {"params": {"target_type": "place", "target_id": "test_place_al"}},
        ),
        ("GET", "/api/follows", {}),
        (
            "PUT",
            "/api/follows/notify",
            {
                "json": {
                    "target_type": "place",
                    "target_uid": "test_place_al",
                    "on": False,
                }
            },
        ),
    ],
)
async def test_sign_in_is_required(session, method, path, kwargs) -> None:
    async with _client(_app(session, user_id=None)) as client:
        r = await client.request(method, path, **kwargs)
    assert r.status_code == 401
    assert _rows(session) == []


@pytest.mark.asyncio
async def test_signed_out_count_is_public(session) -> None:
    async with _client(_app(session)) as client:
        await client.post(
            "/api/follows", json={"target_type": "place", "target_id": "test_place_al"}
        )
    async with _client(_app(session, user_id=None)) as client:
        r = await client.get(
            "/api/follows/count",
            params={"target_type": "place", "target_id": "test_place_al"},
        )
        zero = await client.get(
            "/api/follows/count",
            params={"target_type": "topic", "target_id": "data-centers"},
        )
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    assert r.json() == {
        "target_type": "place",
        "target_id": "test_place_al",
        "follower_count": 1,
    }
    # A real zero, not a made-up number.
    assert zero.json()["follower_count"] == 0
    # Nothing about who follows.
    assert set(r.json()) == {"target_type", "target_id", "follower_count"}


@pytest.mark.asyncio
async def test_unknown_targets_are_404_and_unknown_types_422(session) -> None:
    async with _client(_app(session)) as client:
        missing = await client.post(
            "/api/follows", json={"target_type": "place", "target_id": "nowhere"}
        )
        bad_type = await client.post(
            "/api/follows", json={"target_type": "user", "target_id": "1"}
        )
        blank = await client.post(
            "/api/follows", json={"target_type": "place", "target_id": "   "}
        )
        count_missing = await client.get(
            "/api/follows/count", params={"target_type": "leader", "target_id": "x"}
        )
    assert missing.status_code == 404
    assert bad_type.status_code == 422
    assert blank.status_code == 422
    assert count_missing.status_code == 404
    assert _rows(session) == []


@pytest.mark.asyncio
async def test_list_returns_the_readers_follows_with_names_and_pages(session) -> None:
    async with _client(_app(session)) as client:
        await client.post(
            "/api/follows", json={"target_type": "place", "target_id": "test_place_al"}
        )
        await client.post(
            "/api/follows",
            json={"target_type": "leader", "target_id": "ocd-person/test-0001"},
        )
        everything = await client.get("/api/follows")
        places = await client.get("/api/follows", params={"target_type": "place"})
        one = await client.get(
            "/api/follows",
            params={"target_type": "leader", "target_id": "ocd-person/test-0001"},
        )
        none = await client.get("/api/follows", params={"target_type": "topic"})
    assert everything.headers["cache-control"] == "no-store"
    items = {
        (i["target_type"], i["target_id"]): i for i in everything.json()["follows"]
    }
    assert items[("place", "test_place_al")]["label"] == "Testville"
    assert (
        items[("place", "test_place_al")]["url"]
        == "/jurisdiction/test_place_al"
    )
    assert (
        items[("leader", "ocd-person/test-0001")]["url"]
        == "/person/ocd-person%2Ftest-0001"
    )
    assert [i["target_id"] for i in places.json()["follows"]] == ["test_place_al"]
    assert len(one.json()["follows"]) == 1
    assert none.json() == {"follows": []}


@pytest.mark.asyncio
async def test_list_says_what_kind_of_place_each_is(session) -> None:
    """The site's list of my towns leaves a school district out by this, never by its id (#5524)."""
    async with _client(_app(session)) as client:
        for kind, target in (
            ("place", "test_place_al"),
            ("place", "test_public_schools_0100030"),
            ("topic", "data-centers"),
        ):
            await client.post(
                "/api/follows", json={"target_type": kind, "target_id": target}
            )
        listed = (await client.get("/api/follows")).json()["follows"]
    assert {i["target_id"]: i["place_type"] for i in listed} == {
        "test_place_al": "town",
        "test_public_schools_0100030": "school_district",
        "data-centers": None,
    }


@pytest.mark.asyncio
async def test_list_leaves_out_other_follow_kinds(session) -> None:
    session.add(
        SocialFollow(follower_id=1, target_type="tag", target_uid="everyorg|climate")
    )
    session.commit()
    async with _client(_app(session)) as client:
        r = await client.get("/api/follows")
    assert r.json() == {"follows": []}


# ---------------------------------------------------------------------------------------------- weekly email (#3577)


def _notify_rows(db) -> list[tuple]:
    db.expire_all()
    return sorted(
        (
            f.follower_id,
            f.target_type,
            f.target_uid,
            bool(f.notify),
            f.notify_changed_at is not None,
        )
        for f in db.query(SocialFollow).all()
    )


def _events(db) -> list[tuple]:
    db.expire_all()
    return [
        (e.user_id, e.scope, e.target_uid, e.via)
        for e in db.query(EmailUnsubscribeEvent).order_by(
            EmailUnsubscribeEvent.email_unsubscribe_event_id
        )
    ]


@pytest.mark.asyncio
async def test_a_new_place_follow_turns_the_weekly_email_on(session) -> None:
    async with _client(_app(session)) as client:
        r = await client.post(
            "/api/follows", json={"target_type": "place", "target_id": "test_place_al"}
        )
        listed = await client.get("/api/follows", params={"target_type": "place"})
    assert r.json()["weekly_email"] is True
    assert _notify_rows(session) == [(1, "place", "test_place_al", True, True)]
    assert listed.json()["follows"][0]["notify"] is True


@pytest.mark.asyncio
async def test_a_follow_from_before_the_weekly_email_stays_off(session) -> None:
    """Decision 3: follows made before migration 120 are never backfilled, and a repeat follow leaves them off."""
    session.add(
        SocialFollow(follower_id=1, target_type="place", target_uid="test_place_al")
    )
    session.commit()
    async with _client(_app(session)) as client:
        again = await client.post(
            "/api/follows", json={"target_type": "place", "target_id": "test_place_al"}
        )
        listed = await client.get("/api/follows", params={"target_type": "place"})
    assert again.json()["created"] is False and again.json()["weekly_email"] is False
    assert listed.json()["follows"][0]["notify"] is False
    assert _notify_rows(session) == [(1, "place", "test_place_al", False, False)]


@pytest.mark.asyncio
async def test_put_notify_turns_it_off_and_on_and_records_the_stop_once(
    session,
) -> None:
    body = {"target_type": "place", "target_uid": "test_place_al"}
    async with _client(_app(session)) as client:
        await client.post(
            "/api/follows", json={"target_type": "place", "target_id": "test_place_al"}
        )
        off = await client.put("/api/follows/notify", json={**body, "on": False})
        off_again = await client.put("/api/follows/notify", json={**body, "on": False})
        assert _notify_rows(session) == [(1, "place", "test_place_al", False, True)]
        on = await client.put("/api/follows/notify", json={**body, "on": True})
    assert off.status_code == 200 and off.headers["cache-control"] == "no-store"
    assert off.json() == {**body, "on": False, "changed": True}
    assert off_again.json() == {**body, "on": False, "changed": False}
    assert on.json() == {**body, "on": True, "changed": True}
    assert _notify_rows(session) == [(1, "place", "test_place_al", True, True)]
    # Only the change to off is a stop; the repeat and turning it back on record nothing.
    assert _events(session) == [(1, "place", "test_place_al", "settings")]


@pytest.mark.asyncio
async def test_put_notify_is_404_unless_the_reader_follows_it(session) -> None:
    async with (
        _client(_app(session, user_id=1)) as c1,
        _client(_app(session, user_id=2)) as c2,
    ):
        await c1.post(
            "/api/follows", json={"target_type": "place", "target_id": "test_place_al"}
        )
        theirs = await c2.put(
            "/api/follows/notify",
            json={"target_type": "place", "target_uid": "test_place_al", "on": False},
        )
        nothing = await c1.put(
            "/api/follows/notify",
            json={"target_type": "topic", "target_uid": "data-centers", "on": True},
        )
        leader = await c1.put(
            "/api/follows/notify",
            json={
                "target_type": "leader",
                "target_uid": "ocd-person/test-0001",
                "on": True,
            },
        )
    assert theirs.status_code == 404 and theirs.headers["cache-control"] == "no-store"
    assert nothing.status_code == 404
    # A leader has no email: not a target this route takes.
    assert leader.status_code == 422
    # Reader 2 changed nothing of reader 1's.
    assert _notify_rows(session) == [(1, "place", "test_place_al", True, True)]
    assert _events(session) == []


@pytest.mark.asyncio
async def test_a_new_topic_follow_turns_its_alerts_on_and_the_switch_turns_them_off(session) -> None:
    """#3578: on by default, said out loud by the button; turned off and on again with PUT /api/follows/notify."""
    async with _client(_app(session)) as client:
        followed = await client.post(
            "/api/follows", json={"target_type": "topic", "target_id": "data-centers"}
        )
        off = await client.put(
            "/api/follows/notify",
            json={"target_type": "topic", "target_uid": "data-centers", "on": False},
        )
        on = await client.put(
            "/api/follows/notify",
            json={"target_type": "topic", "target_uid": "data-centers", "on": True},
        )
    assert followed.json()["weekly_email"] is False
    assert followed.json()["topic_alerts"] is True
    assert off.json()["changed"] is True and on.json()["changed"] is True
    assert _notify_rows(session) == [(1, "topic", "data-centers", True, True)]
    assert _events(session) == [(1, "topic", "data-centers", "settings")]


@pytest.mark.asyncio
async def test_a_topic_followed_before_alerts_existed_stays_off(session) -> None:
    session.add(SocialFollow(follower_id=1, target_type="topic", target_uid="data-centers"))
    session.commit()
    async with _client(_app(session)) as client:
        again = await client.post(
            "/api/follows", json={"target_type": "topic", "target_id": "data-centers"}
        )
    assert again.json()["created"] is False and again.json()["topic_alerts"] is False
    assert _notify_rows(session) == [(1, "topic", "data-centers", False, False)]


@pytest.mark.asyncio
async def test_a_leader_follow_never_turns_email_on(session) -> None:
    async with _client(_app(session)) as client:
        r = await client.post(
            "/api/follows", json={"target_type": "leader", "target_id": "ocd-person/test-0001"}
        )
    assert (r.json()["weekly_email"], r.json()["topic_alerts"]) == (False, False)
    assert _notify_rows(session) == [(1, "leader", "ocd-person/test-0001", False, False)]
