"""Unit tests for polite archive.org speaker-still metadata fetcher (#4241)."""

from __future__ import annotations

import json

import httpx
import pytest
from ingestion.openpublica.fetch_archive_stills import (
    ArchiveBlocked,
    _write_jsonl,
    build_speaker_turns,
    classify_title_token,
    fetch_item_metadata,
    match_intros_to_speakers,
)
from ingestion.openpublica.speaker_stills import SpeakerStillRow


@pytest.mark.parametrize(
    "token,expected",
    [
        ("Councilmember", "official"),
        ("mayor.", "official"),
        ("Chief", "staff"),
        ("captain", "staff"),
        ("Reverend", None),
        ("Pastor", None),
        ("Father", None),
        ("Professor", None),
        ("Ms", None),
        (None, None),
    ],
)
def test_classify_title_token_civic_only(token, expected):
    assert classify_title_token(token) == expected


def test_match_intros_and_build_turns():
    segments = [
        {"speaker": 1, "start": 10.0, "end": 40.0},
        {"speaker": 1, "start": 40.0, "end": 90.0},
        {"speaker": 2, "start": 95.0, "end": 160.0},
        {"speaker": 3, "start": 165.0, "end": 220.0},
    ]
    intros = [
        {"start_seconds": 11.0, "title_token": "mayor", "mentions_minor": False},
        {"start_seconds": 96.0, "title_token": "chief", "mentions_minor": True},
        {"start_seconds": 166.0, "title_token": "pastor", "mentions_minor": False},
    ]
    roles, minors = match_intros_to_speakers(segments, intros)
    assert roles == {1: "official", 2: "staff"}
    assert minors == {2}

    turns = build_speaker_turns("m1", segments, roles, minors)
    assert [(t.speaker_number, t.start_seconds, t.end_seconds, t.role, t.mentions_minor) for t in turns] == [
        (1, 10, 90, "official", False),
        (2, 95, 160, "staff", True),
        (3, 165, 220, "unknown", False),
    ]


def test_fetch_item_metadata_stops_on_403():
    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.host == "archive.org"
        return httpx.Response(403)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client, pytest.raises(ArchiveBlocked):
        fetch_item_metadata(client, "item-1", min_interval=0.0)


def test_fetch_item_metadata_retries_on_429(monkeypatch):
    calls = {"n": 0}
    monkeypatch.setattr("ingestion.openpublica.fetch_archive_stills.time.sleep", lambda s: None)

    def handler(req: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, headers={"Retry-After": "1"})
        return httpx.Response(200, json={"files": [{"name": "a.thumbs/a_000060.jpg"}]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        meta = fetch_item_metadata(client, "item-1", min_interval=0.0)
    assert calls["n"] == 2
    assert len(meta["files"]) == 1


def test_write_jsonl(tmp_path):
    out = tmp_path / "stills.jsonl"
    row = SpeakerStillRow("m1", 1, "https://archive.org/download/it/a_000060.jpg", 60, 10, 120)
    assert _write_jsonl(out, [row]) == 1
    parsed = json.loads(out.read_text(encoding="utf-8").strip())
    assert parsed["meeting_id"] == "m1"
    assert parsed["still_seconds"] == 60


def test_match_intros_matched_text_fallback_requires_unique_speaker():
    segments = [
        {"speaker": 4, "start": 10.0, "end": 30.0, "text": "Good morning, I am Chief Alex Rivera."},
        {"speaker": 5, "start": 35.0, "end": 50.0, "text": "My name is Pat Lee."},
        {"speaker": 6, "start": 55.0, "end": 70.0, "text": "My name is Pat Lee."},
    ]
    intros = [
        {"start_seconds": None, "matched_text": "I am Chief Alex Rivera", "title_token": "chief", "mentions_minor": False},
        {"start_seconds": None, "matched_text": "My name is Pat Lee", "title_token": "mayor", "mentions_minor": False},
    ]
    roles, minors = match_intros_to_speakers(segments, intros)
    assert roles == {4: "staff"}
    assert minors == set()


def test_match_intros_prefers_exact_containment_over_neighbor_margin():
    segments = [
        {"speaker": 1, "start": 10.0, "end": 40.0, "text": ""},
        {"speaker": 2, "start": 41.0, "end": 80.0, "text": ""},
    ]
    intros = [
        {"start_seconds": 41.5, "title_token": "mayor", "mentions_minor": False},
    ]
    roles, minors = match_intros_to_speakers(segments, intros)
    assert roles == {2: "official"}
    assert minors == set()
