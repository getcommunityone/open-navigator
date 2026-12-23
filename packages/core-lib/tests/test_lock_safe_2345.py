"""Lock-safe schema helpers (#2345): no DDL (so no lock) when nothing is missing."""

from core_lib.db import lock_safe


class FakeCur:
    def __init__(self, rows=(), fail_first=0):
        self.rows, self.sql, self.fail_first = list(rows), [], fail_first

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        self.sql.append(sql)
        if sql.startswith(("ALTER", "CREATE")) and self.fail_first:
            self.fail_first -= 1
            raise RuntimeError("canceling statement due to lock timeout")

    def fetchall(self):
        return [(r,) for r in self.rows]

    def fetchone(self):
        return (1,) if self.rows else None


class FakeConn:
    def __init__(self, cur):
        self.cur, self.autocommit, self.commits = cur, False, 0

    def cursor(self):
        return self.cur

    def commit(self):
        self.commits += 1


def ddl(cur):
    return [s for s in cur.sql if s.startswith(("ALTER", "CREATE"))]


def test_no_ddl_when_columns_exist():
    cur = FakeCur(rows=["a", "b"])
    assert lock_safe.ensure_columns(FakeConn(cur), "bronze.t", {"a": "int", "b": "text"}) == []
    assert ddl(cur) == []


def test_adds_only_missing_column():
    cur = FakeCur(rows=["a"])
    added = lock_safe.ensure_columns(FakeConn(cur), "bronze.t", {"a": "int", "b": "text"})
    assert added == ["b"]
    assert ddl(cur) == ["ALTER TABLE bronze.t ADD COLUMN IF NOT EXISTS b text"]


def test_retries_then_succeeds_and_gives_up():
    cur = FakeCur(rows=[], fail_first=2)
    assert lock_safe.ensure_columns(FakeConn(cur), "bronze.t", {"b": "text"}, sleep=lambda s: None) == ["b"]
    cur = FakeCur(rows=[], fail_first=99)
    assert lock_safe.ensure_columns(FakeConn(cur), "bronze.t", {"b": "text"}, sleep=lambda s: None) == []
    assert len(ddl(cur)) == lock_safe.MAX_ATTEMPTS


def test_other_errors_are_not_swallowed():
    class Boom(FakeCur):
        def execute(self, sql, params=None):
            if sql.startswith("ALTER"):
                raise RuntimeError("syntax error")
            super().execute(sql, params)

    try:
        lock_safe.ensure_columns(FakeConn(Boom()), "bronze.t", {"b": "text"}, sleep=lambda s: None)
    except RuntimeError as exc:
        assert "syntax" in str(exc)
    else:
        raise AssertionError("should raise")


def test_index_skipped_when_present_and_concurrent_when_not():
    cur = FakeCur(rows=["x"])
    conn = FakeConn(cur)
    assert lock_safe.ensure_index(conn, "bronze.t", "idx_a", "(a)") is False
    assert ddl(cur) == []
    cur = FakeCur(rows=[])
    conn = FakeConn(cur)
    assert lock_safe.ensure_index(conn, "bronze.t", "idx_a", "(a)") is True
    assert ddl(cur) == ["CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_a ON bronze.t (a)"]
    assert conn.autocommit is False


def test_start_up_loaders_use_the_helper_not_a_bare_alter_2345() -> None:
    """Loaders moved onto ensure_columns must not run ADD COLUMN IF NOT EXISTS themselves."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    moved = [
        "ingestion/src/ingestion/irs/bmf_refresh.py",
        "llm/src/llm/votes/extract_votes.py",
        "llm/src/llm/claude/load_pass2.py",
    ]
    for rel in moved:
        text = (root / rel).read_text()
        assert "ADD COLUMN IF NOT EXISTS" not in text, rel
        assert "ensure_columns" in text, rel
