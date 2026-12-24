"""#4366: a result for a quoted name opens at the moment the name is said. No warehouse: the captions are made up."""

from __future__ import annotations

import asyncio
import json

from api.routes import search_postgres as sp

CAPTIONS = [
    {"text": "Good evening, everyone.", "start": 1.2},
    {"text": "The delta plan is a dental question.", "start": 60.0},
    {"text": "We renewed with Delta", "start": 754.9},
    {"text": "Dental's network this year.", "start": 758.0},
    {"text": "Delta Dental again.", "start": 900.0},
]


def test_the_first_caption_that_starts_the_name_wins():
    assert sp.phrase_start_seconds(CAPTIONS, ["delta dental"]) == 754
    assert sp.phrase_start_seconds(json.dumps(CAPTIONS), ["delta dental"]) == 754


def test_words_apart_part_words_and_missing_times_find_nothing():
    assert sp.phrase_start_seconds(CAPTIONS, ["dental delta"]) is None
    assert sp.phrase_start_seconds(CAPTIONS, ["elta dental"]) is None
    assert sp.phrase_start_seconds([{"text": "Delta Dental"}], ["delta dental"]) is None
    assert sp.phrase_start_seconds(None, ["delta dental"]) is None


def _result(video_id: str, url: str) -> sp.SearchResult:
    return sp.SearchResult(
        result_type="document", title="Council", subtitle="", description="", url=url, score=1.0,
        metadata={"video_id": video_id},
    )


def _open(monkeypatch, query: str, rows) -> tuple[list, list]:
    asked: list = []

    class _Conn:
        async def fetch(self, _sql, ids):
            asked.append(sorted(ids))
            if isinstance(rows, Exception):
                raise rows
            return rows

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_a):
            return None

        def acquire(self):
            return self

    async def pool():
        return _Conn()

    monkeypatch.setattr(sp, "get_db_pool", pool)
    out = [_result("yt1", "/meetings/video/yt1"), _result("openpublica:9", "/meetings/openpublica/9")]
    asyncio.run(sp.open_at_quoted_name(query, out))
    return out, asked


def test_only_a_transcript_with_times_gets_a_moment(monkeypatch):
    out, _ = _open(monkeypatch, '"delta dental"', [{"video_id": "yt1", "segments": json.dumps(CAPTIONS)}])
    assert [r.url for r in out] == ["/meetings/video/yt1?t=754", "/meetings/openpublica/9"]
    assert out[0].metadata["start_seconds"] == 754 and "start_seconds" not in out[1].metadata


def test_a_known_spelling_is_found_too(monkeypatch):
    captions = [{"text": "Denta Quest pays for it.", "start": 30}]
    out, _ = _open(monkeypatch, '"dentaquest"', [{"video_id": "yt1", "segments": captions}])
    assert out[0].url.endswith("?t=30")


def test_words_without_quotes_and_a_missing_column_change_nothing(monkeypatch):
    out, asked = _open(monkeypatch, "delta dental", [])
    assert asked == [] and out[0].url == "/meetings/video/yt1"
    out, _ = _open(monkeypatch, '"delta dental"', RuntimeError("no segments"))
    assert out[0].url == "/meetings/video/yt1"
