"""``transcribe --archive-item <id>`` reads an archive.org item through the archive_audio route (#3119). No real call."""

from __future__ import annotations

import pytest
from llm.gemini import audio_extract as ae
from llm.gemini import openpublica_audio as op

BASE = [
    "transcribe",
    "--video-id",
    "openpublica:3397",
    "--minutes",
    "60",
    "--place",
    "Pelham",
    "--state",
    "AL",
    "--date",
    "2026-07-07",
    "--cap-usd",
    "1",
]


def test_archive_item_url_takes_a_bare_identifier_only():
    assert op.archive_item_url(" civicclerk-pelhamal-3397 ") == "https://archive.org/details/civicclerk-pelhamal-3397"
    assert op.archive_identifier(op.archive_item_url("a.b_c-1")) == "a.b_c-1"  # download_audio reads it back
    for bad in ("", "https://archive.org/details/x", "../etc", "a b", "-leading-dash"):
        with pytest.raises(ValueError):
            op.archive_item_url(bad)


def test_diarization_route_names_the_route_table():
    assert op.diarization_route(None) == "youtube_url"
    assert op.diarization_route("https://archive.org/download/item/meeting.mp4") == "archive_audio"
    assert op.diarization_route("https://archive.org/details/item") == "archive_audio"
    assert op.diarization_route("https://city.gov/video/meeting.mp4") is None  # not a route in the table


def test_the_flag_becomes_the_items_media_url(monkeypatch):
    seen = {}

    def fake(ns):
        seen["media_url"] = ns.media_url
        return 0

    monkeypatch.setattr(ae, "run_transcribe", fake)
    monkeypatch.setattr(ae.fail, "load_env", lambda: None)
    assert ae.main([*BASE, "--archive-item", "civicclerk-pelhamal-3397"]) == 0
    assert seen["media_url"] == "https://archive.org/details/civicclerk-pelhamal-3397"


def test_a_bad_identifier_or_both_flags_stop_before_any_run(monkeypatch):
    monkeypatch.setattr(ae, "run_transcribe", lambda ns: pytest.fail("must not run"))
    monkeypatch.setattr(ae.fail, "load_env", lambda: None)
    with pytest.raises(SystemExit) as bad:
        ae.main([*BASE, "--archive-item", "https://archive.org/details/x"])
    assert bad.value.code == 2
    with pytest.raises(SystemExit) as both:
        ae.main([*BASE, "--archive-item", "x", "--media-url", "https://archive.org/download/x/a.mp4"])
    assert both.value.code == 2
