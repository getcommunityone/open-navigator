"""The meeting lookup admin server's --check (#3432): tools load, and a missing database is a clear FAIL."""

from __future__ import annotations

import pytest

pytest.importorskip("ingestion.meeting_lookup")

from navigator_mcp import meeting_lookup_admin


def test_check_lists_tools_and_fails_without_database(monkeypatch, capsys):
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: False)
    monkeypatch.delenv("OPEN_NAVIGATOR_DATABASE_URL", raising=False)
    assert meeting_lookup_admin.main(["--check"]) == 1
    out = capsys.readouterr().out
    assert "meeting_lookup_done" in out and "meeting_lookup_step" in out
    assert (
        "meeting_lookup_set_aside" in out and "FAIL: OPEN_NAVIGATOR_DATABASE_URL" in out
    )
