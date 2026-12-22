"""Tests for ingestion.internet_archive.captions (#5012): no network, no database."""

from __future__ import annotations

import httpx
import pytest
from ingestion.internet_archive import captions as cap


def test_pick_caption_file_prefers_english_vtt_then_asr_srt():
    files = [
        {"name": "meeting.mp4"},
        {"name": "meeting.es.srt"},
        {"name": "meeting.en.asr.srt"},
        {"name": "meeting.vtt"},
        {"name": "meeting.en.vtt"},
    ]
    assert cap.pick_caption_file(files) == "meeting.en.vtt"
    assert cap.pick_caption_file(files[:3]) == "meeting.en.asr.srt"
    assert cap.pick_caption_file([{"name": "meeting.mp4"}]) is None


def test_parse_caption_text_strips_headers_timestamps_tags_and_duplicates():
    raw = """WEBVTT
Kind: captions
Language: en

1
00:00:00.000 --> 00:00:02.000
<c>The council</c> called the meeting to order.

2
00:00:02.000 --> 00:00:04.000
The council called the meeting to order.

3
00:00:04.000 --> 00:00:07.000
We will vote on the budget next.
"""
    plain, cues = cap.parse_caption_text(raw)
    assert cues == 3
    assert plain == (
        "The council called the meeting to order.\nWe will vote on the budget next."
    )


def test_polite_client_stops_on_403():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(cap.Blocked):
        cap.PoliteClient(client, delay=0, sleep=lambda s: None).get(
            "https://archive.org/metadata/test/files"
        )


def test_fetch_one_saves_raw_and_plain_text(tmp_path):
    vtt = "WEBVTT\n\n00:00:00.000 --> 00:00:03.000\nMotion approved.\n"

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/files"):
            return httpx.Response(
                200, json={"result": [{"name": "test.en.vtt"}, {"name": "test.mp4"}]}
            )
        return httpx.Response(200, text=vtt)

    client = cap.PoliteClient(
        httpx.Client(transport=httpx.MockTransport(handler)),
        delay=0,
        sleep=lambda s: None,
    )
    res = cap.fetch_one(client, "test-item", "tuscaloosa_0177256", tmp_path)
    assert res.caption_file == "test.en.vtt"
    assert res.cue_count == 1
    assert res.chars == len("Motion approved.")
    assert (tmp_path / "text" / "test-item.txt").read_text() == "Motion approved."


def test_load_rows_builds_bronze_tuples_from_manifest(tmp_path):
    txt_dir = tmp_path / "text"
    txt_dir.mkdir()
    (txt_dir / "item-1.txt").write_text("Motion carried unanimously.", encoding="utf-8")
    (tmp_path / "manifest.jsonl").write_text(
        '{"identifier":"item-1","caption_file":"item-1.en.vtt","text_path":"'
        + str(txt_dir / "item-1.txt")
        + '","cue_count":5}\n'
        '{"identifier":"item-2","caption_file":null,"text_path":null,"cue_count":0,"error":"missing"}\n',
        encoding="utf-8",
    )
    rows = cap.load_rows(tmp_path)
    assert len(rows) == 2
    by_id = {r[0]: r for r in rows}
    assert by_id["item-1"][1] == "item-1.en.vtt"
    assert by_id["item-1"][2] == "Motion carried unanimously."
    assert by_id["item-1"][4] == 5
    assert by_id["item-1"][5] == "ok"
    assert by_id["item-2"][5] == "error"
