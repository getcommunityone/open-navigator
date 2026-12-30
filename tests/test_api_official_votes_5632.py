"""GET /api/places/{jurisdiction_id}/official-votes (#5632). Every name, place and vote here is made up."""

from __future__ import annotations

import json
from datetime import date
from unittest.mock import AsyncMock, patch

import asyncpg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.routes import official_votes

PLACE = "testville_0100001"
URL = f"/api/places/{PLACE}/official-votes"
TOPICS = [
    {
        "query_id": "zoning-regulations",
        "title": "Zoning regulations",
        "votes": 9,
        "split": 1,
    },
    {"query_id": "data-centers", "title": "Data centers", "votes": 2, "split": 1},
]


def row(**over):
    return {
        "roll_call_item_id": "a1", "jurisdiction_id": PLACE, "jurisdiction_name": "Testville", "state_code": "AL",
        "state": "Alabama", "body_name": "City Council", "meeting_date": date(2026, 9, 1), "item_title": "Test data center rules",
        "result": "passed", "action": None, "yes_count": 2, "no_count": 1, "is_split": True, "names_known": True,
        "source": "clerk_record", "source_url": "https://testville.example.gov/record.pdf", "video_id": "abcdefghijk",
        "total": 2, "split_total": 1,
        "members": json.dumps([{"name": "Alder", "vote": "yes"}, {"name": "Birch", "vote": "yes"}, {"name": "Cedar", "vote": "no"}]),
        "topics": json.dumps([{"query_id": "data-centers", "title": "Data centers"}]),
        **over,
    }  # fmt: skip


class Conn:
    def __init__(self, topics=(), items=(), error=None):
        self.topics, self.items, self.error, self.calls = (
            list(topics),
            list(items),
            error,
            [],
        )

    async def fetch(self, sql, *params):
        self.calls.append((sql, params))
        if self.error:
            raise self.error
        return self.topics if sql == official_votes.TOPICS_SQL else self.items

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    def acquire(self):
        return self


def get(conn: Conn, url: str = URL):
    app = FastAPI()
    app.include_router(official_votes.router, prefix="/api")
    with (
        patch(
            "api.routes.official_votes.get_db_pool", new=AsyncMock(return_value=conn)
        ),
        patch("api.routes.official_votes.ensure_officials", new=AsyncMock()),
    ):
        return TestClient(app).get(url)


def test_each_vote_carries_every_members_own_vote_and_its_source():
    body = get(Conn(TOPICS, [row()])).json()
    [item] = body["items"]
    assert item["members"] == [
        {"name": "Alder", "vote": "yes"}, {"name": "Birch", "vote": "yes"}, {"name": "Cedar", "vote": "no"},
    ]  # fmt: skip
    assert (item["yes"], item["no"], item["is_split"], item["result"]) == (
        2,
        1,
        True,
        "passed",
    )
    assert item["meeting_date"] == "2026-09-01"
    assert item["meeting_href"] == "/meetings/video/abcdefghijk"
    assert item["source_label"] == "The clerk’s meeting record"
    assert (body["total"], body["split_total"]) == (2, 1)


def test_a_record_that_names_no_one_is_served_with_no_names_and_no_count():
    [item] = get(
        Conn(
            TOPICS,
            [
                row(
                    names_known=False,
                    yes_count=None,
                    no_count=None,
                    is_split=False,
                    members=None,
                )
            ],
        )
    ).json()["items"]
    assert (
        item["members"] == []
        and item["yes"] is None
        and item["no"] is None
        and item["names_known"] is False
    )
    assert item["result"] == "passed"


def test_no_official_gets_a_total_a_score_or_a_rank():
    body = get(Conn(TOPICS, [row()])).json()
    assert set(body) == {
        "jurisdiction_id",
        "topic",
        "topics",
        "items",
        "total",
        "split_total",
    }
    assert set(body["items"][0]["members"][0]) == {"name", "vote"}


def test_topics_with_pages_of_their_own_come_first():
    assert [t["query_id"] for t in get(Conn(TOPICS, [row()])).json()["topics"]] == [
        "data-centers",
        "zoning-regulations",
    ]


def test_picking_a_topic_and_the_order():
    conn = Conn(TOPICS, [row()])
    assert (
        get(conn, f"{URL}?topic=data-centers&limit=5").json()["topic"] == "data-centers"
    )
    sql, params = conn.calls[1]
    assert params == (PLACE, "data-centers", 5)
    assert "ORDER BY is_split DESC, meeting_date DESC" in sql


@pytest.mark.parametrize(
    "url",
    [
        f"{URL}?topic=Data%20Centers",
        f"{URL}?topic=x';--",
        f"{URL}?limit=0",
        f"{URL}?limit=101",
    ],
)
def test_a_bad_topic_or_limit_is_refused_before_any_query(url):
    conn = Conn(TOPICS, [row()])
    assert get(conn, url).status_code in (400, 422) and conn.calls == []


def test_a_residents_name_and_home_address_in_a_title_are_not_served():
    title = "Rezoning the home of Pat Tester at 12 Maple Lane; Pat Tester"
    [item] = get(Conn(TOPICS, [row(item_title=title)])).json()["items"]
    assert "Tester" not in item["title"] and "12 Maple" not in item["title"]


def test_only_a_web_address_is_served_as_the_source():
    [item] = get(Conn(TOPICS, [row(source_url="javascript:alert(1)")])).json()["items"]
    assert item["source_url"] is None


def test_a_meeting_with_no_certain_recording_has_no_link_of_ours():
    [item] = get(Conn(TOPICS, [row(video_id=None)])).json()["items"]
    assert item["meeting_href"] is None and item["source_url"]


def test_a_place_with_no_votes_by_name_answers_empty():
    conn = Conn()
    body = get(conn).json()
    assert body["items"] == [] and body["topics"] == [] and body["total"] == 0
    assert len(conn.calls) == 1


def test_before_the_tables_are_published_the_answer_is_empty_not_an_error():
    r = get(Conn(error=asyncpg.UndefinedTableError("missing")))
    assert r.status_code == 200 and r.json()["items"] == []


def test_a_failure_says_nothing_about_the_database():
    r = get(Conn(error=RuntimeError("secret host")))
    assert r.status_code == 500 and "secret" not in r.text


def test_a_title_the_privacy_step_gives_nothing_back_for_is_not_served(monkeypatch):
    from api.routes import official_votes

    monkeypatch.setattr(official_votes, "redact_text", lambda *a, **k: None)
    item = official_votes._item(row(item_title="Pat Sample of 12 Test Lane"), None)
    assert item.title == official_votes.TITLE_NOT_SHOWN
