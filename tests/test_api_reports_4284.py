"""Reader reports (#4284): what is kept, what is taken out, and what is refused. The table is SQLite."""

from __future__ import annotations

import re
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from loguru import logger
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.models import ErrorReport
from api.routes import reports

ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "packages/hosting/scripts/neon/migrations/131_error_report.sql"
SUMMARY = {"record_type": "meeting_summary", "record_id": "4411", "kind": "wrong_fact", "page_path": "/meetings/4411"}
CHAT = {
    "question": "How many videos are there on this site?",
    "answer": "The provided meetings show only two videos.",
    "sources": [{"title": "Council meeting", "url": "/meetings/7"}],
    "model": "test-model",
    "prompt_version": "2026-12-17.1",
}
ANSWER = {"record_type": "chat_answer", "kind": "wrong_fact", "page_path": "/ask", "chat": CHAT}


@pytest.fixture
def site(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    ErrorReport.__table__.create(engine)
    session = sessionmaker(bind=engine)
    monkeypatch.setattr(reports, "_open_session", session)
    app = FastAPI()
    app.include_router(reports.router)
    return TestClient(app), session


def _rows(session):
    with session() as db:
        return db.query(ErrorReport).order_by(ErrorReport.created_at).all()


def test_a_report_on_a_summary_is_kept_and_waits(site):
    client, session = site
    r = client.post("/api/reports", json={**SUMMARY, "state_code": "AL", "place": "Testville", "note": "The vote was 4 to 3."})
    assert r.status_code == 201 and r.json() == {"stored": True}
    (row,) = _rows(session)
    assert (row.status, row.report_count, row.record_id, row.place, row.note) == ("new", 1, "4411", "Testville", "The vote was 4 to 3.")
    assert row.chat_sources is None and row.reviewed_at is None


def test_a_chat_answer_is_kept_with_what_the_reader_saw(site):
    client, session = site
    assert client.post("/api/reports", json=ANSWER).status_code == 201
    (row,) = _rows(session)
    assert (row.chat_question, row.chat_answer) == (CHAT["question"], CHAT["answer"])
    assert (row.chat_sources, row.chat_model, row.chat_prompt_version) == (CHAT["sources"], "test-model", "2026-12-17.1")


def test_contact_details_are_taken_out_everywhere(site):
    client, session = site
    private = "me@example.org or (205) 555-0199"
    chat = {**CHAT, "question": f"Write to {private}", "answer": f"Call {private}"}
    assert client.post("/api/reports", json={**ANSWER, "chat": chat, "note": private, "place": private}).status_code == 201
    (row,) = _rows(session)
    kept = f"{row.note} {row.place} {row.chat_question} {row.chat_answer}"
    assert "@" not in kept and "555" not in kept


def test_the_page_keeps_its_scope_and_nothing_else_typed(site):
    client, session = site
    path = "/search?state=AL&q=my+name&address=1+Main+St&city=Tuscaloosa&token=abc#me"
    client.post("/api/reports", json={"record_type": "page", "kind": "out_of_date", "page_path": path})
    assert _rows(session)[0].page_path == "/search?state=AL&city=Tuscaloosa"


def test_the_same_report_adds_to_the_count_until_it_is_reviewed(site):
    client, session = site
    for _ in range(3):
        assert client.post("/api/reports", json=SUMMARY).status_code == 201
    assert [r.report_count for r in _rows(session)] == [3]
    client.post("/api/reports", json={**SUMMARY, "note": "Another thing"})
    assert len(_rows(session)) == 2
    with session() as db:
        db.query(ErrorReport).update({"status": "fixed"})
        db.commit()
    client.post("/api/reports", json=SUMMARY)
    assert sorted((r.status, r.report_count) for r in _rows(session)) == [("fixed", 1), ("fixed", 3), ("new", 1)]


@pytest.mark.parametrize(
    "bad",
    [
        {"record_type": "person"},
        {"kind": "boring"},
        {"record_id": None},
        {"record_id": "1; x"},
        {"page_path": "https://elsewhere.example/"},
        {"page_path": "//elsewhere.example/"},
        {"state_code": "Alabama"},
        {"kind": "other"},
        {"kind": "other", "note": "  "},
        {"note": "x" * 2001},
        {"note": "http://a.example http://b.example www.c.example"},
        {"email": "me@example.org"},
        {"chat": CHAT},
        {"record_type": "chat_answer"},
    ],
)
def test_bad_reports_are_refused(site, bad):
    client, session = site
    assert client.post("/api/reports", json={**SUMMARY, **bad}).status_code == 422
    assert _rows(session) == []


def test_a_source_link_cannot_carry_a_script(site):
    client, _ = site
    chat = {**CHAT, "sources": [{"title": "x", "url": "javascript:alert(1)"}]}
    assert client.post("/api/reports", json={**ANSWER, "chat": chat}).status_code == 422


def test_a_flood_stops_for_the_day_but_a_repeat_still_counts(site, monkeypatch):
    client, session = site
    monkeypatch.setattr(reports, "MAX_PER_DAY", 2)
    codes = [client.post("/api/reports", json={**SUMMARY, "record_id": str(i)}).status_code for i in range(3)]
    assert codes == [201, 201, 429]
    assert client.post("/api/reports", json={**SUMMARY, "record_id": "0"}).status_code == 201
    with session() as db:
        for row in db.query(ErrorReport):
            row.created_at -= timedelta(days=2)
        db.commit()
    assert client.post("/api/reports", json={**SUMMARY, "record_id": "9"}).status_code == 201


def test_a_failed_save_says_so_and_logs_no_text(site, monkeypatch):
    client, _ = site

    def broken():
        raise RuntimeError("INSERT ... secret words")

    monkeypatch.setattr(reports, "_open_session", broken)
    lines: list[str] = []
    sink = logger.add(lines.append, level="DEBUG")
    try:
        r = client.post("/api/reports", json={**SUMMARY, "note": "secret words"})
    finally:
        logger.remove(sink)
    assert r.status_code == 503 and "secret" not in r.text
    assert "RuntimeError" in "".join(lines) and "secret" not in "".join(lines)


def test_the_migration_and_the_model_are_the_same_table():
    sql = MIGRATION.read_text()
    body = sql.split("CREATE TABLE IF NOT EXISTS public.error_report (")[1].split("PRIMARY KEY")[0]
    columns = re.findall(r"^ {4}([a-z_]+) +(?:uuid|text|jsonb|integer|timestamptz)", body, re.MULTILINE)
    assert columns == [c.name for c in ErrorReport.__table__.columns]
    for check in ErrorReport.__table__.constraints:
        if str(check.name).startswith("ck_"):
            rule = re.search(rf"CONSTRAINT {check.name} CHECK \((.*?)\),?\n(?: {{4}}CONSTRAINT|\);)", sql, re.DOTALL)
            assert rule and re.sub(r"\s", "", rule.group(1)) == re.sub(r"\s", "", str(check.sqltext)), check.name


def test_no_copy_or_public_reader_can_see_the_table():
    from hosting.neon.sync_public_to_neon import RUNTIME_OWNED

    from api.data_version import RUNTIME_WRITTEN_TABLES

    assert "error_report" in RUNTIME_WRITTEN_TABLES and "error_report" in RUNTIME_OWNED
    assert re.search(r"^PII_EXCLUDE_TABLES .*\berror_report\b", (ROOT / "Makefile").read_text(), re.MULTILINE)
    revokes = (MIGRATION.parent / "119_revoke_public_reader_runtime_tables.sql").read_text()
    assert "'error_report'" in revokes and "REVOKE SELECT ON TABLE public.error_report" in MIGRATION.read_text()


def test_the_site_serves_the_route_with_a_limit():
    main = (ROOT / "api/main.py").read_text()
    assert "app.include_router(reports_routes.router)" in main and '"/api/reports": "' in main
