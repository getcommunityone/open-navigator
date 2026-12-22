"""Tests for bronze_events_analysis_ai sequence floor guard (#4841)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from llm.enrichment import analysis_id_guard as guard

REPO_ROOT = Path(__file__).resolve().parents[3]


class _FakeCursor:
    def __init__(self, conn: _FakeConn) -> None:
        self._conn = conn
        self._result: tuple[Any, ...] | None = None

    def __enter__(self) -> _FakeCursor:
        return self

    def __exit__(self, *_exc: object) -> bool:
        return False

    def execute(self, query: Any, params: Any = None) -> None:
        text = query.as_string(self._conn) if hasattr(query, "as_string") else str(query)
        if params is not None and not hasattr(query, "as_string"):
            # psycopg2 fills placeholders with Python %-formatting, so a literal % must be written %% (#4938).
            text % (params if isinstance(params, dict) else tuple(params))
        self._conn.executed.append((text, params))

        if "pg_advisory_xact_lock" in text:
            self._result = (None,)
        elif "pg_get_serial_sequence" in text:
            self._result = self._conn.seq_row
        elif "to_regclass" in text:
            tbl = params[0]
            self._result = (tbl in self._conn.table_maxes,)
        elif "SELECT COALESCE(" in text:
            # Extract quoted table name from `FROM "schema"."table"`
            table_part = text.split(" FROM ", 1)[1].strip()
            schema, rel = [p.strip('"') for p in table_part.split(".", 1)]
            self._result = (self._conn.table_maxes.get(f"{schema}.{rel}", 0),)
        elif "SELECT last_value, is_called FROM" in text:
            self._result = (self._conn.last_value, self._conn.is_called)
        elif "SELECT setval(" in text:
            self._conn.setval_calls.append(params)
            self._result = (params[1],)
        else:
            raise AssertionError(f"Unexpected SQL: {text}")

    def fetchone(self) -> tuple[Any, ...] | None:
        return self._result


class _FakeConn:
    def __init__(
        self,
        *,
        table_maxes: dict[str, int],
        last_value: int,
        is_called: bool = True,
        seq_row: tuple[str, str, str] | None = (
            "bronze",
            "bronze_events_analysis_ai_id_seq",
            "bronze.bronze_events_analysis_ai_id_seq",
        ),
    ) -> None:
        self.table_maxes = table_maxes
        self.last_value = last_value
        self.is_called = is_called
        self.seq_row = seq_row
        self.executed: list[tuple[str, Any]] = []
        self.setval_calls: list[Any] = []
        self.commits = 0
        self.rollbacks = 0
        self.encoding = "UTF8"

    def cursor(self) -> _FakeCursor:
        return _FakeCursor(self)

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1


def _patch_sql_compose(monkeypatch: pytest.MonkeyPatch) -> None:
    """Allow psycopg2.sql.Composed.as_string(_FakeConn) without a libpq connection."""

    class _SimpleSQL:
        def __init__(self, text: str) -> None:
            self._text = text

        def format(self, *args: _SimpleSQL) -> _SimpleSQL:
            return _SimpleSQL(self._text.format(*(a._text for a in args)))

        def as_string(self, _conn: Any) -> str:
            return self._text

    class _SimpleIdentifier(_SimpleSQL):
        def __init__(self, name: str) -> None:
            super().__init__(f'"{name}"')

    class _SimpleModule:
        SQL = _SimpleSQL
        Identifier = _SimpleIdentifier

    monkeypatch.setattr(guard, "sql", _SimpleModule)


def test_raises_sequence_when_below_append_only_mart_max(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_sql_compose(monkeypatch)
    conn = _FakeConn(
        table_maxes={
            "bronze.bronze_events_analysis_ai": 17010,
            "gold.event_meeting": 82245,
            "gold.event_decision": 82079,
            "gold.event_topic": 82087,
        },
        last_value=17023,
        is_called=True,
    )

    bumped = guard.ensure_analysis_id_sequence_above_event_marts(conn)

    assert bumped == 82245
    assert conn.setval_calls == [("bronze.bronze_events_analysis_ai_id_seq", 82245)]
    assert conn.commits == 1
    assert conn.rollbacks == 0


def test_raises_sequence_when_not_called_and_equal_to_max(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_sql_compose(monkeypatch)
    conn = _FakeConn(
        table_maxes={"gold.event_decision": 100},
        last_value=100,
        is_called=False,
    )

    bumped = guard.ensure_analysis_id_sequence_above_event_marts(conn)

    assert bumped == 100
    assert conn.setval_calls == [("bronze.bronze_events_analysis_ai_id_seq", 100)]


def test_never_lowers_sequence_when_already_above_max(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_sql_compose(monkeypatch)
    conn = _FakeConn(
        table_maxes={
            "bronze.bronze_events_analysis_ai": 17010,
            "gold.event_meeting": 82245,
            "gold.event_decision": 82079,
        },
        last_value=100000,
        is_called=True,
    )

    bumped = guard.ensure_analysis_id_sequence_above_event_marts(conn)

    assert bumped is None
    assert conn.setval_calls == []
    assert conn.commits == 1


def test_skips_cleanly_when_no_serial_sequence(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_sql_compose(monkeypatch)
    conn = _FakeConn(
        table_maxes={"gold.event_decision": 82079},
        last_value=1,
        seq_row=None,
    )

    assert guard.ensure_analysis_id_sequence_above_event_marts(conn) is None
    assert conn.setval_calls == []
    assert conn.commits == 1


def test_raises_when_max_exceeds_int4_range(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_sql_compose(monkeypatch)
    conn = _FakeConn(
        table_maxes={"gold.event_decision": guard.INT4_MAX},
        last_value=100000,
    )

    with pytest.raises(RuntimeError, match="integer"):
        guard.ensure_analysis_id_sequence_above_event_marts(conn)
    assert conn.setval_calls == []
    assert conn.rollbacks == 1


def test_both_analysis_writers_invoke_sequence_guard() -> None:
    cache_loader = (
        REPO_ROOT / "packages/llm/src/llm/enrichment/load_analysis_cache_to_bronze.py"
    ).read_text(encoding="utf-8")
    live_loader = (
        REPO_ROOT / "packages/llm/src/llm/enrichment/load_meeting_transcripts.py"
    ).read_text(encoding="utf-8")

    assert "ensure_analysis_id_sequence_above_event_marts(conn)" in cache_loader
    assert live_loader.count("ensure_analysis_id_sequence_above_event_marts(conn)") == 1
