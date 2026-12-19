"""#4804: the analysis save applies each table migration once per process, not once per meeting."""

from __future__ import annotations

from typing import Self

from llm.gemini import persist_policy_analysis_bronze as persist


class _Cursor:
    def __init__(self, log: list[str]) -> None:
        self._log = log

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def execute(self, sql: str) -> None:
        self._log.append(sql)


class _Conn:
    def __init__(self, dsn: str) -> None:
        self.dsn = dsn
        self.executed: list[str] = []
        self.commits = 0

    def cursor(self) -> _Cursor:
        return _Cursor(self.executed)

    def commit(self) -> None:
        self.commits += 1


def test_two_saves_apply_each_migration_once(monkeypatch, tmp_path) -> None:
    (tmp_path / "018_policy_legislation_linkage.sql").write_text(
        "-- 018", encoding="utf-8"
    )
    (tmp_path / "106_policy_decisions_primary_theme.sql").write_text(
        "-- 106", encoding="utf-8"
    )
    monkeypatch.setattr(persist, "_MIGRATIONS_DIR", tmp_path)
    monkeypatch.setattr(persist, "_APPLIED_MIGRATIONS", set())

    first, second = _Conn("dbname=a"), _Conn("dbname=a")
    for conn in (first, second):
        persist.ensure_legislation_tables(conn)
        persist.ensure_policy_decision_theme_column(conn)

    assert first.executed == ["-- 018", "-- 106"]
    assert second.executed == []
    assert second.commits == 0


def test_another_database_still_gets_its_migrations(monkeypatch, tmp_path) -> None:
    (tmp_path / "018_policy_legislation_linkage.sql").write_text(
        "-- 018", encoding="utf-8"
    )
    monkeypatch.setattr(persist, "_MIGRATIONS_DIR", tmp_path)
    monkeypatch.setattr(persist, "_APPLIED_MIGRATIONS", set())

    a, b = _Conn("dbname=a"), _Conn("dbname=b")
    persist.ensure_legislation_tables(a)
    persist.ensure_legislation_tables(b)

    assert a.executed == ["-- 018"]
    assert b.executed == ["-- 018"]


def test_a_failed_migration_is_tried_again(monkeypatch, tmp_path) -> None:
    (tmp_path / "018_policy_legislation_linkage.sql").write_text(
        "-- 018", encoding="utf-8"
    )
    monkeypatch.setattr(persist, "_MIGRATIONS_DIR", tmp_path)
    monkeypatch.setattr(persist, "_APPLIED_MIGRATIONS", set())

    class _Boom(_Conn):
        def cursor(self) -> _Cursor:
            raise RuntimeError("lock timeout")

    try:
        persist.ensure_legislation_tables(_Boom("dbname=a"))
    except RuntimeError:
        pass
    ok = _Conn("dbname=a")
    persist.ensure_legislation_tables(ok)
    assert ok.executed == ["-- 018"]
