"""Unit tests for VidNavigator transcript fetcher/loader (#4901)."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import httpx
import pytest
from ingestion.internet_archive.vidnavigator_transcripts import (
    VidNavigatorBlocked,
    fetch_transcript,
    load_cached_into_db,
    parse_vidnavigator_payload,
)


def test_parse_vidnavigator_payload_filters_blank_and_rounds():
    payload = {
        "status": "success",
        "data": {
            "video_info": {"duration": 120.5},
            "transcript": [
                {"text": "  Good afternoon  ", "start": 10.1234, "end": 12.6789},
                {"text": "   ", "start": 13.0, "end": 14.0},
            ],
        },
    }
    segs, dur = parse_vidnavigator_payload(payload)
    assert dur == 120.5
    assert segs == [{"start": 10.12, "end": 12.68, "text": "Good afternoon"}]


def test_fetch_transcript_stops_on_429_and_403():
    for status in (403, 429):
        client = MagicMock(spec=httpx.Client)
        client.post.return_value = httpx.Response(status, text="blocked")
        with pytest.raises(VidNavigatorBlocked):
            fetch_transcript(client, "fake-key", "abc12345678")


def test_fetch_transcript_returns_none_on_404():
    client = MagicMock(spec=httpx.Client)
    client.post.return_value = httpx.Response(404, json={"status": "error"})
    assert fetch_transcript(client, "fake-key", "abc12345678") is None


def test_load_cached_into_db_upserts_valid_segments(tmp_path: Path):
    payload = {
        "data": {
            "video_info": {"duration": 60},
            "transcript": [{"text": "Call to order.", "start": 1.0, "end": 3.0}],
        }
    }
    (tmp_path / "yt123456789.json").write_text(json.dumps(payload), encoding="utf-8")
    cur = MagicMock()
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value = cur

    loaded = load_cached_into_db(conn, tmp_path, [("ia-id-1", "yt123456789"), ("ia-id-2", "missing")])
    assert loaded == 1
    assert conn.commit.called
