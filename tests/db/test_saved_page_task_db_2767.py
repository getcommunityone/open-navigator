"""#2767: ``bronze.bronze_saved_page_task`` on a real Postgres (the throwaway ``seeded_db`` cluster)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime

import psycopg2
import pytest
from scrapers.state_directories.save_page_queue import SavedPageTask, TaskStore, skip

from tests.test_failure_grid_800 import is_disposable_dsn

DB = "saved_page_task_2767_test"


@pytest.fixture
def store(seeded_db: str) -> Iterator[TaskStore]:
    dsn = seeded_db.replace("/postgres?", f"/{DB}?")
    assert is_disposable_dsn(dsn)
    admin = psycopg2.connect(seeded_db)
    admin.autocommit = True
    try:
        with admin.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {DB}")
            cur.execute(f"CREATE DATABASE {DB}")
        conn = psycopg2.connect(dsn)
        try:
            s = TaskStore(conn)
            s.ensure()
            s.ensure()  # idempotent
            yield s
        finally:
            conn.close()
    finally:
        with admin.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {DB}")
        admin.close()


def _t(url: str, state: str = "PA") -> SavedPageTask:
    return SavedPageTask(url=url, state_code=state, kind="state_directory", reason="error")


@pytest.mark.db
def test_add_is_idempotent_and_keeps_status(store) -> None:
    assert store.add([_t("https://a.example/1"), _t("https://a.example/2")]) == 2
    first = store.next_todo()
    store.save(skip(first))
    assert store.add([_t("https://a.example/1"), _t("https://a.example/3")]) == 1
    assert store.get(first.task_id).status == "skipped"
    assert store.progress() == {"todo": 2, "done": 0, "skipped": 1, "total": 3}


@pytest.mark.db
def test_next_wraps_and_previous_walks_back(store) -> None:
    store.add([_t(f"https://a.example/{i}") for i in range(1, 4)])
    a = store.next_todo()
    b = store.next_todo(after=a.task_id)
    c = store.next_todo(after=b.task_id)
    assert [a.url, b.url, c.url] == ["https://a.example/1", "https://a.example/2", "https://a.example/3"]
    assert store.next_todo(after=c.task_id).task_id == a.task_id  # wraps round
    assert store.previous(c.task_id).task_id == b.task_id
    assert store.previous(a.task_id) is None


@pytest.mark.db
def test_save_records_what_the_save_yielded(store) -> None:
    store.add([_t("https://a.example/1")])
    t = store.next_todo()
    when = datetime(2026, 12, 16, 3, 0, tzinfo=UTC)
    from dataclasses import replace

    store.save(replace(t, status="done", saved_path="/cache/PA/x.html", links_found=12, submitted_at=when))
    got = store.get(t.task_id)
    assert (got.status, got.saved_path, got.links_found, got.submitted_at) == ("done", "/cache/PA/x.html", 12, when)
    assert store.next_todo() is None
    assert store.progress()["done"] == 1


@pytest.mark.db
def test_the_table_refuses_unknown_status_and_kind(store) -> None:
    with store.conn.cursor() as cur, pytest.raises(psycopg2.errors.CheckViolation):
        cur.execute(
            "INSERT INTO bronze.bronze_saved_page_task (url, kind, status) VALUES ('https://x', 'league', 'live')"
        )
    store.conn.rollback()
