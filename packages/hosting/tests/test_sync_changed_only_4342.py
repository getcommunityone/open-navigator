"""Unit tests for --changed-only and --max-upload-mb in sync_public_to_neon (#4342)."""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from hosting.neon import sync_public_to_neon as sync


class _FakeLocalCursor:
    def __init__(self, payload: bytes, cols: list[tuple[str, str]]):
        self._payload = payload
        self._cols = cols

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        return None

    def fetchall(self):
        return list(self._cols)

    def copy_expert(self, sql, buf):
        buf.write(self._payload)


class _FakeLocalConn:
    def __init__(self, payload: bytes, cols: list[tuple[str, str]] | None = None):
        self.payload = payload
        self.cols = cols if cols is not None else [("id", "integer"), ("name", "text")]

    def cursor(self):
        return _FakeLocalCursor(self.payload, self.cols)

    def close(self):
        return None


class _FakeTargetCursor:
    def __init__(self, row_count: int, existing=None):
        self.row_count = row_count
        self.existing = existing
        self.executed: list[str] = []
        self._last = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        s = str(sql)
        self.executed.append(s)
        if "SELECT count(*) FROM public." in s:
            self._last = (self.row_count,)
        elif "SELECT relkind FROM pg_class" in s:
            self._last = self.existing
        else:
            self._last = None

    def fetchone(self):
        return self._last

    def fetchall(self):
        return []

    def copy_expert(self, sql, buf):
        self.executed.append(f"COPY_IN:{len(buf.read())}")


class _FakeTargetConn:
    def __init__(self, row_count: int = 2, existing=None):
        self.cur = _FakeTargetCursor(row_count, existing=existing)
        self.committed = 0
        self.rolled_back = 0
        self.closed = 0

    def cursor(self):
        return self.cur

    def commit(self):
        self.committed += 1

    def rollback(self):
        self.rolled_back += 1

    def close(self):
        self.closed = 1


def test_default_fingerprint_path_validates_target():
    assert sync.default_fingerprint_path("lakebase") == Path("data/cache/publish_fingerprints_lakebase.json")
    assert sync.default_fingerprint_path("prod") == Path("data/cache/publish_fingerprints_prod.json")
    with pytest.raises(ValueError):
        sync.default_fingerprint_path("../escape")


def test_load_and_save_fingerprints_round_trip(tmp_path):
    fp = tmp_path / "nested" / "fp.json"
    assert sync.load_fingerprints(fp) == {}

    payload = {"event": {"sha256": "abc123", "bytes": 42, "rows": 3, "published_at": "2026-12-19T00:00:00+00:00"}}
    sync.save_fingerprints(fp, payload)
    assert sync.load_fingerprints(fp) == payload

    fp.write_text("{not json", encoding="utf-8")
    assert sync.load_fingerprints(fp) == {}

    fp.write_text(json.dumps(["wrong"]), encoding="utf-8")
    assert sync.load_fingerprints(fp) == {}


def test_hash_stream_sha256_rewinds():
    buf = io.BytesIO(b"hello\tworld\n" * 100)
    buf.seek(5)
    expected = hashlib.sha256(buf.getvalue()).hexdigest()
    assert sync.hash_stream_sha256(buf) == expected
    assert buf.tell() == 0


def test_upload_limit_problem():
    mb = 1024 * 1024
    assert sync.upload_limit_problem(0, 5 * mb, None) is None
    assert sync.upload_limit_problem(2 * mb, 3 * mb, 5.0) is None
    problem = sync.upload_limit_problem(2 * mb, 4 * mb, 5.0)
    assert problem is not None
    assert "6.0 MB" in problem and "5.0" in problem


def test_copy_one_detailed_skips_unchanged_without_touching_target():
    payload = b"1\talpha\n2\tbeta\n"
    digest = hashlib.sha256(payload).hexdigest()
    local = _FakeLocalConn(payload)
    target = _FakeTargetConn()
    fps = {"demo": {"sha256": digest, "bytes": len(payload), "rows": 2}}

    res = sync._copy_one_detailed(local, target, "demo", changed_only=True, fingerprints=fps)
    assert res == sync.CopyResult(rows=2, bytes_sent=len(payload), sha256=digest, skipped=True)
    assert target.cur.executed == []
    assert target.committed == 0


def test_copy_one_detailed_refuses_before_upload_when_over_limit():
    payload = b"x" * (2 * 1024 * 1024)
    local = _FakeLocalConn(payload)
    target = _FakeTargetConn()

    with pytest.raises(sync.UploadLimitReached, match="max-upload-mb"):
        sync._copy_one_detailed(
            local,
            target,
            "big_tbl",
            uploaded_bytes=1 * 1024 * 1024,
            max_upload_mb=2.0,
        )
    assert target.cur.executed == []
    assert target.committed == 0


def test_copy_one_detailed_copies_when_digest_changed():
    payload = b"1\tgamma\n2\tdelta\n"
    digest = hashlib.sha256(payload).hexdigest()
    local = _FakeLocalConn(payload)
    target = _FakeTargetConn(row_count=2)
    fps = {"demo": {"sha256": "stale-digest", "bytes": 10, "rows": 1}}

    res = sync._copy_one_detailed(local, target, "demo", changed_only=True, fingerprints=fps)
    assert res.skipped is False
    assert res.rows == 2
    assert res.bytes_sent == len(payload)
    assert res.sha256 == digest
    assert target.committed == 1


def test_main_changed_only_and_limit_exit_code_6(tmp_path, monkeypatch):
    fp = tmp_path / "fp.json"
    unchanged_bytes = b"1\tsame\n"
    unchanged_sha = hashlib.sha256(unchanged_bytes).hexdigest()
    sync.save_fingerprints(
        fp,
        {"tbl_a_same": {"sha256": unchanged_sha, "bytes": len(unchanged_bytes), "rows": 1}},
    )

    monkeypatch.setattr(sync, "LOCAL_DB_URL", "postgresql://u:p@localhost:5433/open_navigator")
    monkeypatch.setattr(sync, "_target_url", lambda t: "postgresql://u:p@remote.example/open_navigator")
    monkeypatch.setattr(sync, "_preflight_resolves", lambda url: None)
    monkeypatch.setattr(sync, "_local_object_bytes", lambda conn, name: 1024)
    monkeypatch.setattr(sync, "_target_sizes", lambda conn, names: (0, {}))
    monkeypatch.setattr(sync, "load_model_docs", dict)
    monkeypatch.setattr(sync, "add_warehouse_keys", lambda *a: 0)

    local_conn = MagicMock()
    neon_conn = MagicMock()
    neon_conn.closed = 0
    monkeypatch.setattr(
        sync.psycopg2,
        "connect",
        lambda url, **kw: local_conn if "localhost" in url else neon_conn,
    )

    calls: list[str] = []

    def fake_copy_detailed(local, neon, name, *args, changed_only=False, fingerprints=None, uploaded_bytes=0, max_upload_mb=None):
        calls.append(name)
        if name == "tbl_a_same":
            assert changed_only is True
            return sync.CopyResult(rows=1, bytes_sent=len(unchanged_bytes), sha256=unchanged_sha, skipped=True)
        if name == "tbl_b_ok":
            return sync.CopyResult(rows=2, bytes_sent=512, sha256="newsha", skipped=False)
        raise sync.UploadLimitReached(f"{name}: over limit")

    monkeypatch.setattr(sync, "_copy_one_detailed", fake_copy_detailed)

    rc = sync.main(
        [
            "--target", "lakebase",
            "--only", "tbl_a_same", "tbl_b_ok", "tbl_z_big",
            "--changed-only",
            "--max-upload-mb", "1.0",
            "--fingerprint-file", str(fp),
        ]
    )
    assert rc == 6
    assert calls == ["tbl_a_same", "tbl_b_ok", "tbl_z_big"]
    saved = sync.load_fingerprints(fp)
    assert saved["tbl_a_same"]["sha256"] == unchanged_sha
    assert saved["tbl_b_ok"]["sha256"] == "newsha"
    assert "tbl_z_big" not in saved


def test_main_rejects_nonpositive_max_upload_mb():
    assert sync.main(["--max-upload-mb", "0"]) == 2
    assert sync.main(["--max-upload-mb", "-5"]) == 2


def test_main_dry_run_reports_sizes_and_upload_cap(tmp_path, monkeypatch):
    fp = tmp_path / "fp.json"
    sync.save_fingerprints(fp, {"tbl_a": {"sha256": "abc", "bytes": 100, "rows": 1}})
    monkeypatch.setattr(sync, "LOCAL_DB_URL", "postgresql://u:p@localhost:5433/open_navigator")
    monkeypatch.setattr(sync, "_local_object_bytes", lambda conn, name: 3 * 1024 * 1024)
    local_conn = MagicMock()
    monkeypatch.setattr(sync.psycopg2, "connect", lambda url, **kw: local_conn)

    rc = sync.main(
        [
            "--target", "lakebase",
            "--only", "tbl_a", "tbl_b",
            "--dry-run",
            "--changed-only",
            "--max-upload-mb", "5.0",
            "--fingerprint-file", str(fp),
        ]
    )
    assert rc == 0
    local_conn.close.assert_called_once()
