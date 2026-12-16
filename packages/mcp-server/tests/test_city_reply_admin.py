"""The city replies admin server's --check (#4060): tools load, and a missing database is a clear FAIL."""

from __future__ import annotations

import pytest

pytest.importorskip("ingestion.city_questions")

from navigator_mcp import city_reply_admin


def test_check_lists_tools_and_fails_without_a_database(monkeypatch, capsys):
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: False)
    monkeypatch.delenv("OPEN_NAVIGATOR_DATABASE_URL", raising=False)
    assert city_reply_admin.main(["--check"]) == 1
    out = capsys.readouterr().out
    assert "city_reply_queue" in out and "city_reply_record" in out and "city_reply_report" in out
    assert "city_reply_owner_decision" in out
    assert "FAIL: OPEN_NAVIGATOR_DATABASE_URL is not set" in out
