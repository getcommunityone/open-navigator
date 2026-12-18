"""The reader reports admin server's --check (#4289): tools load, and a missing database is a clear FAIL."""

from __future__ import annotations

import pytest

pytest.importorskip("ingestion.reader_reports")

from navigator_mcp import reader_reports_admin


def test_check_lists_tools_and_fails_without_a_database(monkeypatch, capsys):
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: False)
    for name in ("OPEN_NAVIGATOR_DATABASE_URL", "READER_REPORTS_DATABASE_URL"):
        monkeypatch.delenv(name, raising=False)
    assert reader_reports_admin.main(["--check"]) == 1
    out = capsys.readouterr().out
    assert "report_queue" in out and "report_decide" in out and "report_counts" in out
    assert "FAIL: OPEN_NAVIGATOR_DATABASE_URL is not set" in out
