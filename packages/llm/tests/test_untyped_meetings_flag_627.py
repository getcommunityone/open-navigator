"""#627: --include-untyped-meetings reaches fetch_videos, and --newest turns it on. No database: fetch_videos is faked."""

from __future__ import annotations

import pytest
from llm.gemini import meeting_transcript_policy as mtp


@pytest.fixture()
def calls(monkeypatch):
    seen: list[dict] = []

    def fake_fetch(db_url, jurisdiction_id, **kwargs):
        seen.append(kwargs)
        return [object()]  # one row, so select_bronze_videos does not exit

    monkeypatch.setattr(mtp, "fetch_videos", fake_fetch)
    monkeypatch.setattr(mtp, "_database_url", lambda explicit=None: "postgresql://x@localhost/db")
    return seen


def _args(*argv: str):
    return mtp.build_parser().parse_args(["--jurisdiction-id", "tuscaloosa_0177256", *argv])


def test_off_by_default(calls):
    mtp.select_bronze_videos(_args(), "tuscaloosa_0177256")
    assert calls[-1]["include_untyped_meetings"] is False


def test_the_flag_turns_it_on(calls):
    args = _args("--include-untyped-meetings")
    assert args.include_untyped_meetings is True
    mtp.select_bronze_videos(args, "tuscaloosa_0177256")
    assert calls[-1]["include_untyped_meetings"] is True


def test_newest_turns_it_on(calls):
    mtp.select_bronze_videos(_args("--newest", "10"), "tuscaloosa_0177256", newest_n=10)
    assert calls[-1]["include_untyped_meetings"] is True
