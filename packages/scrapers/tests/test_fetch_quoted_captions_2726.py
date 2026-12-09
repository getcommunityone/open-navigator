"""#2726: the quoted-video caption fetch picks the untimed YouTube quotes and stops on a block. No network or database."""

from __future__ import annotations

from typing import Any

from scrapers.youtube import fetch_quoted_captions as fq


def test_priority_list_is_the_untimed_youtube_quotes_only() -> None:
    pages = {
        "http://a/api/topics/1/states?quotes_per_state=3": {
            "newest": [
                {"video_id": "AAAAAAAAAAA", "start_seconds": None},
                {"video_id": "BBBBBBBBBBB", "start_seconds": 61.0},  # already starts at the quote
                {"video_id": "openpublica:m1", "start_seconds": None},  # not YouTube
            ]
        },
        "http://a/api/topics/2/states?quotes_per_state=3": {"newest": [{"video_id": "AAAAAAAAAAA", "start_seconds": None}]},
    }
    got = fq.quoted_video_ids("http://a", [1, 2], get_json=lambda u: pages[u])
    assert got == {"AAAAAAAAAAA": 2}


class _Conn:
    def __init__(self) -> None:
        self.stored: list[str] = []

    def cursor(self):
        conn = self

        class _Cur:
            rowcount = 1

            def execute(self, sql: str, params: dict[str, Any]) -> None:
                conn.stored.append(params["video_id"])

            def close(self) -> None:
                pass

        return _Cur()

    def commit(self) -> None:
        pass


class _Blocked(Exception):
    pass


def test_run_stores_segments_records_captionless_and_stops_at_the_first_block() -> None:
    conn = _Conn()
    answers = {"v1": {"segments": [{"start": 1.0, "text": "x"}]}, "v2": None, "v3": _Blocked(), "v4": {"segments": [{"start": 2, "text": "y"}]}}
    unavailable: list[str] = []

    def fetch(v: str):
        a = answers[v]
        if isinstance(a, Exception):
            raise a
        return a

    sleeps: list[float] = []
    stats = fq.run(
        conn, ["v1", "v2", "v3", "v4"], fetch=fetch, blocked=(_Blocked,),
        record_unavailable=lambda _c, v: unavailable.append(v), delay=6.0, sleep=sleeps.append,
    )
    assert stats == {"stored": 1, "no_captions": 1, "tried": 3, "blocked": True}
    assert conn.stored == ["v1"] and unavailable == ["v2"]  # v4 was never asked for
    assert len(sleeps) == 2 and all(s >= 6.0 for s in sleeps)  # slow, and no sleep-and-retry after the block


def test_store_keeps_the_text_and_only_fills_missing_segments() -> None:
    assert "raw_text" not in fq.STORE_SEGMENTS_SQL and "segments IS NULL" in fq.STORE_SEGMENTS_SQL


def test_a_video_without_usable_captions_is_recorded_and_the_run_goes_on() -> None:
    class _Unplayable(Exception):
        pass

    unavailable: list[str] = []

    def fetch(v: str):  # noqa: ANN202
        if v == "v1":
            raise _Unplayable()
        return {"segments": [{"start": 1.0, "text": "x"}]}

    stats = fq.run(
        _Conn(), ["v1", "v2"], fetch=fetch, blocked=(_Blocked,), skippable=(_Unplayable,),
        record_unavailable=lambda _c, v: unavailable.append(v), delay=0, sleep=lambda _s: None,
    )
    assert stats == {"stored": 1, "no_captions": 1, "tried": 2, "blocked": False} and unavailable == ["v1"]
