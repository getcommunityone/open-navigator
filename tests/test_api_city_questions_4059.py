"""Ask the city (#4059): the question, where it goes, and what is kept. The pool is mocked; the API's own tables are SQLite."""

from __future__ import annotations

from datetime import timedelta

import asyncpg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.models import CityQuestionAsk, CityQuestionReply
from api.routes import city_questions as cq

JID = "testville_0100001"
CAP = {"area_label": "Downtown", "license_cap": 150, "license_cap_scope": "homes in larger buildings", "license_count": None}
ABOUT = {"topic": "short-term-rentals", "jurisdiction_id": JID, "question_key": "license_count"}
ASK = {"topic": "short-term-rentals", "state": "AL", "city": "Testville"}


class _Conn:
    def __init__(self):
        self.places = [{"jurisdiction_id": JID, "name": "Testville", "website_url": "https://testville.gov", "jurisdiction_type": "city"}]
        self.caps = [CAP]
        self.topic_contact = []
        self.office = [{"email": None, "phone": "(205) 555-0100", "source_url": "https://league.example"}]

    async def fetch(self, sql, *args):
        if "FROM place_law_area" in sql:
            return self.caps
        if "FROM place_topic_contact" in sql:
            return self.topic_contact
        if "FROM jurisdiction_contact" in sql:
            return self.office
        return self.places


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        conn = self.conn

        class A:
            async def __aenter__(self):
                return conn

            async def __aexit__(self, *a):
                return False

        return A()


@pytest.fixture
def site(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    for model in (CityQuestionAsk, CityQuestionReply):
        model.__table__.create(engine)
    session = sessionmaker(bind=engine)
    conn = _Conn()

    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(cq, "get_db_pool", pool)
    monkeypatch.setattr(cq, "_open_session", session)
    app = FastAPI()
    app.include_router(cq.router)
    return TestClient(app), conn, session


def test_a_place_with_caps_gets_the_exact_question(site):
    client, _, _ = site
    body = client.get("/api/city-questions", params=ASK).json()
    assert body["available"] is True and body["question"]["key"] == "license_count"
    assert "1. Downtown: limit of 150, for homes in larger buildings" in body["question"]["body"]
    assert body["contact"] == {
        "email": None, "phone": "(205) 555-0100", "source_url": "https://league.example", "website_url": "https://testville.gov",
    }  # fmt: skip
    assert body["last_asked_on"] is None and body["has_pending_reply"] is False


def test_a_place_whose_law_is_not_read_gets_the_general_question(site):
    client, conn, _ = site
    conn.caps = []
    q = client.get("/api/city-questions", params=ASK).json()["question"]
    assert q["key"] == "license_rules" and "need a license or permit" in q["body"]


def test_the_topics_own_office_comes_first(site):
    client, conn, _ = site
    conn.topic_contact = [{"email": "str@testville.gov", "phone": None, "source_url": "https://testville.gov/str"}]
    contact = client.get("/api/city-questions", params=ASK).json()["contact"]
    # One source for both fields: city hall's phone is not mixed in under the topic page's link.
    assert (contact["email"], contact["phone"], contact["source_url"]) == ("str@testville.gov", None, "https://testville.gov/str")


def test_nothing_to_ask(site):
    client, conn, _ = site
    assert client.get("/api/city-questions", params={**ASK, "topic": "data-centers"}).json()["available"] is False
    conn.caps = [{**CAP, "license_count": 90}]
    assert client.get("/api/city-questions", params=ASK).json()["available"] is False
    conn.caps, conn.places = [CAP], conn.places * 2  # two cities of one name
    assert client.get("/api/city-questions", params=ASK).json()["available"] is False


def test_a_city_is_not_confused_with_the_township_around_it(site):
    client, conn, _ = site
    town = {"jurisdiction_id": "testville_0100002", "name": "Testville", "website_url": None, "jurisdiction_type": "town"}
    conn.places = [town, *conn.places]
    assert client.get("/api/city-questions", params=ASK).json()["jurisdiction_id"] == JID
    conn.places = [town, town]
    assert client.get("/api/city-questions", params=ASK).json()["available"] is False


def test_asking_keeps_a_date_and_a_count_and_expires(site):
    client, _, session = site
    for _ in range(2):
        assert client.post("/api/city-questions/asked", json={**ABOUT, "method": "email"}).status_code == 204
    with session() as db:
        row = db.query(CityQuestionAsk).one()
        assert row.ask_count == 2
    assert client.get("/api/city-questions", params=ASK).json()["last_asked_on"] == row.last_asked_on.isoformat()
    with session() as db:
        db.query(CityQuestionAsk).one().last_asked_on = cq._today() - timedelta(days=cq.ASKED_DAYS + 1)
        db.commit()
    assert client.get("/api/city-questions", params=ASK).json()["last_asked_on"] is None


def test_a_reply_waits_for_review_without_contact_details(site):
    client, _, session = site
    text = "Hi, 87 downtown. Pat, pat@testville.gov, (205) 555-0199 or 205-555-0198"
    r = client.post("/api/city-questions/replies", json={**ABOUT, "reply_text": text, "source_url": "https://testville.gov/str"})
    assert r.status_code == 201 and r.json() == {"stored": True}
    with session() as db:
        row = db.query(CityQuestionReply).one()
        assert row.status == "pending" and "87 downtown" in row.reply_text
        assert "@" not in row.reply_text and "555" not in row.reply_text
    body = client.get("/api/city-questions", params=ASK).json()
    assert body["has_pending_reply"] is True and "87" not in str(body)


@pytest.mark.parametrize(
    "bad",
    [{"reply_text": " "}, {"source_url": "javascript:alert(1)"}, {"replied_on": "2999-01-01"}, {"email": "me@example.org"}, {"topic": "other"}, {"jurisdiction_id": "x"}],
)
def test_bad_replies_are_refused(site, bad):
    client, _, session = site
    assert client.post("/api/city-questions/replies", json={**ABOUT, "reply_text": "It is 87.", **bad}).status_code == 422
    with session() as db:
        assert db.query(CityQuestionReply).count() == 0


def test_an_unknown_place_is_not_stored(site):
    client, conn, session = site
    conn.places = []
    assert client.post("/api/city-questions/replies", json={**ABOUT, "reply_text": "It is 87."}).status_code == 404
    with session() as db:
        assert db.query(CityQuestionReply).count() == 0


def test_unknown_caps_mean_no_question_not_the_wrong_one(site):
    client, conn, _ = site
    real = conn.fetch

    async def fetch(sql, *args):
        if "FROM place_law_area" in sql:
            raise asyncpg.exceptions.UndefinedColumnError("license_cap")
        return await real(sql, *args)

    conn.fetch = fetch
    assert client.get("/api/city-questions", params=ASK).json()["available"] is False


def test_a_flood_of_replies_for_one_place_stops(site):
    client, _, session = site
    codes = [client.post("/api/city-questions/replies", json={**ABOUT, "reply_text": "It is 87."}).status_code for _ in range(cq.MAX_WAITING + 1)]
    assert codes == [201] * cq.MAX_WAITING + [409]
    with session() as db:
        assert db.query(CityQuestionReply).count() == cq.MAX_WAITING


@pytest.mark.parametrize("phone", ["2055551234", "205 5551234", "205.555.1234", "+1 (205) 555-1234", "555-1234"])
def test_phone_numbers_are_removed_however_written(phone):
    assert cq.without_contact_details(f"87 issued, call {phone}.") == "87 issued, call [phone removed]."


def test_an_email_in_the_link_is_not_kept(site):
    client, _, session = site
    for url, code in (("https://x.gov/r?email=a@b.com#me", 201), ("https://x.gov/a%40b.com", 422), ("https://x.gov/code?nodeId=25", 201)):
        assert client.post("/api/city-questions/replies", json={**ABOUT, "reply_text": "It is 87.", "source_url": url}).status_code == code
    with session() as db:
        assert {r.source_url for r in db.query(CityQuestionReply)} == {"https://x.gov/r", "https://x.gov/code?nodeId=25"}


def test_numbers_in_a_reply_survive_the_redaction():
    assert cq.without_contact_details("150 cap, 87 issued on 2026-12-01 for 2025-2026; see https://x.gov/a/2055550100") == (
        "150 cap, 87 issued on 2026-12-01 for 2025-2026; see https://x.gov/a/2055550100"
    )
