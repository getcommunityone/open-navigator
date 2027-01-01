"""#3034: the LocalView caption job orders its to-do list, stores segments, and backs off then stops on a block.

No network and no database: a fake connection records the SQL parameters.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from scrapers.youtube import fetch_localview_captions as fl
from scrapers.youtube.fetch_localview_captions import Candidate


class _Blocked(Exception):
    pass


class _NoTrack(Exception):
    pass


class _Conn:
    def __init__(self, rowcount: int = 1, rows: list[tuple] | None = None) -> None:
        self.executed: list[tuple[str, dict[str, Any]]] = []
        self.rowcount = rowcount
        self.rows = rows or []
        self.commits = 0

    def cursor(self):
        conn = self

        class _Cur:
            @property
            def rowcount(self) -> int:
                return conn.rowcount

            def execute(self, sql: str, params: dict[str, Any]) -> None:
                conn.executed.append((sql, params))

            def fetchall(self) -> list[tuple]:
                return conn.rows

            def fetchone(self) -> tuple:
                return conn.rows[0]

            def close(self) -> None:
                pass

        return _Cur()

    def commit(self) -> None:
        self.commits += 1


def _seg(vid: str) -> dict[str, Any]:
    return {"video_id": vid, "segments": [{"text": "public comment", "start": 1.0, "duration": 2.0}], "language": "en"}


def test_topic_meetings_then_priority_states_then_newest() -> None:
    rows = [
        Candidate("oldDEtopic0", "DE", date(2020, 1, 1), True),
        Candidate("newTXother0", "TX", date(2026, 1, 1), False),
        Candidate("newALother0", "AL", date(2025, 1, 1), False),
        Candidate("oldALother0", "AL", date(2019, 1, 1), False),
        Candidate("nodateGA000", "GA", None, False),
        Candidate("newGAtopic0", "GA", date(2024, 1, 1), True),
    ]
    got = [c.video_id for c in fl.order_candidates(rows, topic_first=True)]
    assert got == ["newGAtopic0", "oldDEtopic0", "newALother0", "oldALother0", "nodateGA000", "newTXother0"]


def test_without_topic_first_the_states_lead() -> None:
    rows = [Candidate("DEtopic0000", "DE", date(2026, 1, 1), True), Candidate("ALother0000", "AL", date(2020, 1, 1), False)]
    assert [c.video_id for c in fl.order_candidates(rows, topic_first=False)] == ["ALother0000", "DEtopic0000"]


def test_load_candidates_passes_the_state_and_retry_window() -> None:
    conn = _Conn(rows=[("AAAAAAAAAAA", "DE", date(2025, 5, 1), 1)])
    got = fl.load_candidates(conn, state="de", retry_days=14)
    assert got == [Candidate("AAAAAAAAAAA", "DE", date(2025, 5, 1), True)]
    assert conn.executed[0][1] == {"state": "DE", "retry_days": 14, "decision_recordings": False}
    sql = conn.executed[0][0]
    assert "document_source = 'localview'" in sql and "segments IS NULL" in sql


def test_decision_recordings_asks_only_for_recordings_with_decisions_5989() -> None:
    conn = _Conn(rows=[])
    assert fl.load_candidates(conn, decision_recordings=True) == []
    sql, params = conn.executed[0]
    assert params["decision_recordings"] is True
    assert "NOT %(decision_recordings)s OR d.video_id IN" in sql and "stg_decision_media_anchor" in sql


def test_store_keeps_an_existing_rows_text_and_source() -> None:
    # The upsert only fills segments on a conflicting row: text and transcript_source are not in its SET list.
    set_clause = fl.STORE_SQL.split("DO UPDATE SET", 1)[1]
    assert "raw_text" not in set_clause and "transcript_source" not in set_clause
    assert "segments IS NULL" in set_clause
    conn = _Conn()
    assert fl.store_segments(conn, "AAAAAAAAAAA", _seg("AAAAAAAAAAA")) is True
    params = conn.executed[0][1]
    assert params["raw_text"] == "public comment" and '"start": 1.0' in params["segments"]


def test_run_reports_fetched_no_captions_and_failed() -> None:
    conn = _Conn()
    unavailable: list[str] = []

    def fetch(vid: str):
        if vid == "nocaps00000":
            return None
        if vid == "private0000":
            raise _NoTrack()
        if vid == "boom0000000":
            raise RuntimeError("bad payload")
        return _seg(vid)

    rep = fl.run(
        conn,
        ["good0000000", "nocaps00000", "private0000", "boom0000000", "good1111111"],
        fetch=fetch,
        blocked=(_Blocked,),
        skippable=(_NoTrack,),
        record_unavailable=lambda c, v: unavailable.append(v),
        sleep=lambda s: None,
    )
    assert rep.as_dict() == {"tried": 5, "fetched": 2, "no_captions": 2, "failed": 1, "blocked": False}
    assert rep.fetched_ids == ["good0000000", "good1111111"]
    assert unavailable == ["nocaps00000", "private0000"]


def test_a_block_backs_off_once_and_retries_that_video() -> None:
    calls: list[str] = []
    slept: list[float] = []

    def fetch(vid: str):
        calls.append(vid)
        if calls.count(vid) == 1 and vid == "AAAAAAAAAAA":
            raise _Blocked()
        return _seg(vid)

    rep = fl.run(_Conn(), ["AAAAAAAAAAA", "BBBBBBBBBBB"], fetch=fetch, blocked=(_Blocked,), record_unavailable=lambda c, v: None, backoff=300, delay=0, sleep=slept.append)
    assert calls == ["AAAAAAAAAAA", "AAAAAAAAAAA", "BBBBBBBBBBB"]
    assert 300 in slept and rep.fetched == 2 and not rep.blocked


def test_a_second_block_stops_the_run() -> None:
    calls: list[str] = []

    def fetch(vid: str):
        calls.append(vid)
        raise _Blocked()

    rep = fl.run(_Conn(), ["AAAAAAAAAAA", "BBBBBBBBBBB"], fetch=fetch, blocked=(_Blocked,), record_unavailable=lambda c, v: None, sleep=lambda s: None)
    assert rep.blocked is True and rep.tried == 1
    assert calls == ["AAAAAAAAAAA", "AAAAAAAAAAA"]  # never moves on to the next video


def test_repeated_failures_stop_the_run() -> None:
    def fetch(vid: str):
        raise RuntimeError("down")

    rep = fl.run(_Conn(), [f"v{i:010d}" for i in range(10)], fetch=fetch, blocked=(_Blocked,), record_unavailable=lambda c, v: None, max_consecutive_failures=3, sleep=lambda s: None)
    assert rep.failed == 3 and rep.tried == 3


def test_limit_caps_the_videos_tried() -> None:
    rep = fl.run(_Conn(), ["AAAAAAAAAAA", "BBBBBBBBBBB", "CCCCCCCCCCC"], fetch=_seg, blocked=(_Blocked,), record_unavailable=lambda c, v: None, limit=2, sleep=lambda s: None)
    assert rep.tried == 2


def test_coverage_counts() -> None:
    conn = _Conn(rows=[(243885, 145, 12)])
    assert fl.coverage(conn, state="") == {"meetings": 243885, "timed": 145, "with_comments": 12}


@pytest.mark.parametrize("argv", [["--help"]])
def test_cli_has_help(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as e:
        fl.main(argv)
    assert e.value.code == 0


def test_main_turns_webshare_off_before_any_fetch(monkeypatch: pytest.MonkeyPatch) -> None:
    import sys
    import types

    monkeypatch.setenv("YOUTUBE_USE_WEBSHARE", "1")

    class _Stop(Exception):
        pass

    def _connect(_url: str):
        raise _Stop()

    monkeypatch.setitem(sys.modules, "psycopg2", types.SimpleNamespace(connect=_connect))
    bt = types.ModuleType("scrapers.youtube.backfill_transcripts")
    bt._resolve_database_url = lambda: "postgresql://x"  # type: ignore[attr-defined]
    bt.record_transcript_unavailable = lambda *a, **k: None  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "scrapers.youtube.backfill_transcripts", bt)
    with pytest.raises(_Stop):
        fl.main(["--list-only"])
    import os

    assert os.environ["YOUTUBE_USE_WEBSHARE"] == "0"


def test_fetch_one_asks_the_client_for_no_retry_on_block(monkeypatch: pytest.MonkeyPatch) -> None:
    import sys
    import types

    seen: dict[str, Any] = {}

    def _fetch(video_id: str, **kw: Any) -> dict[str, Any]:
        seen.update(kw)
        return _seg(video_id)

    errs = types.ModuleType("youtube_transcript_api._errors")
    for name in ("NoTranscriptFound", "TranscriptsDisabled", "VideoUnavailable"):
        setattr(errs, name, type(name, (Exception,), {}))
    monkeypatch.setitem(sys.modules, "youtube_transcript_api", types.ModuleType("youtube_transcript_api"))
    monkeypatch.setitem(sys.modules, "youtube_transcript_api._errors", errs)
    client = types.ModuleType("scrapers.youtube.transcript_api_client")
    client.fetch_transcript_from_api = _fetch  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "scrapers.youtube.transcript_api_client", client)
    assert fl.fetch_one("AAAAAAAAAAA")["segments"]
    assert seen["retry_on_block"] is False
