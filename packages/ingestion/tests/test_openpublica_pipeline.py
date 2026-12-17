"""Unit tests for the Open Publica client and bronze loader (#2190). No network."""
from __future__ import annotations

import json
from datetime import date

import pytest
from ingestion.openpublica.client import (
    OpenPublicaBlocked,
    OpenPublicaClient,
    _retry_after_seconds,
    meeting_page_url,
    reduce_transcript,
    youtube_video_id,
)
from ingestion.openpublica.load import government_record, meeting_record


class _Resp:
    def __init__(self, status: int, payload=None, headers=None):
        self.status_code = status
        self._payload = payload
        self.headers = headers or {}

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class _Http:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []
        self.kwargs = None

    def __call__(self, **kwargs):
        self.kwargs = kwargs
        return self

    def get(self, url, params=None):
        self.calls.append((url, dict(params or {})))
        return self.responses.pop(0)

    def close(self):
        pass


def _client(responses, sleeps):
    http = _Http(responses)
    return OpenPublicaClient(min_interval=0, http_factory=http, sleep=sleeps.append), http


@pytest.mark.parametrize(
    "url,expected",
    [
        ("https://www.youtube.com/watch?v=55VBttrpjRM", "55VBttrpjRM"),
        ("https://youtu.be/55VBttrpjRM?t=3", "55VBttrpjRM"),
        ("https://www.youtube.com/live/55VBttrpjRM", "55VBttrpjRM"),
        ("https://www.youtube.com/embed/55VBttrpjRM", "55VBttrpjRM"),
        ("https://bellevue.granicus.com/MediaPlayer.php?clip_id=1", None),
        ("https://www.youtube.com/watch?v=short", None),
        (None, None),
    ],
)
def test_youtube_video_id(url, expected):
    assert youtube_video_id(url) == expected


def test_identifies_as_open_navigator():
    _, http = _client([], [])
    assert http.kwargs["headers"]["User-Agent"].startswith("open-navigator")


def test_retry_after_is_honoured_on_429():
    sleeps: list[float] = []
    client, http = _client([_Resp(429, headers={"Retry-After": "7"}), _Resp(200, {"data": [], "meta": {}})], sleeps)
    assert client.get_json("https://api.openpublica.com/v1/stats") == {"data": [], "meta": {}}
    assert 7.0 in sleeps
    assert len(http.calls) == 2


def test_retry_after_fallback_and_cap():
    assert _retry_after_seconds(None, 3) == 8.0
    assert _retry_after_seconds("99999", 0) == 300.0
    assert _retry_after_seconds("soon", 1) == 2.0


def test_404_returns_none():
    client, _ = _client([_Resp(404)], [])
    assert client.get_json("https://api.openpublica.com/v1/meetings/x") is None


def test_iter_meetings_follows_has_more():
    page1 = {"data": [{"meeting_id": "a"}] * 100, "meta": {"has_more": True}}
    page2 = {"data": [{"meeting_id": "b"}], "meta": {"has_more": False}}
    client, http = _client([_Resp(200, page1), _Resp(200, page2)], [])
    rows = list(client.iter_meetings("tuscaloosa-alabama", start_date="2026-01-01"))
    assert len(rows) == 101
    assert [c[1]["page"] for c in http.calls] == [1, 2]
    assert http.calls[0][1]["government_id"] == "tuscaloosa-alabama"
    assert http.calls[0][1]["start_date"] == "2026-01-01"


def test_iter_governments_stops_on_short_page():
    client, http = _client([_Resp(200, {"data": [{"government_id": "x"}] * 3})], [])
    assert len(list(client.iter_governments())) == 3
    assert len(http.calls) == 1


def test_meeting_record_parses_and_keeps_source():
    m = {
        "meeting_id": "6b0cc4544a5f01856079990a",
        "government_id": "tuscaloosa-alabama",
        "title": "Tuscaloosa City Council Meeting",
        "epoch_timestamp": 1795561163,
        "duration_seconds": 1028.6,
        "category_name": "City Council & Commissions",
        "summary": "# Summary",
        "topics": [{"topic": "Economic Development", "conversation_percentage": 29}],
        "source_url": "https://www.youtube.com/watch?v=55VBttrpjRM",
        "transcript_url": "https://example.com/t.json",
    }
    r = meeting_record(m)
    assert r["video_id"] == "55VBttrpjRM"
    assert r["meeting_date"] == date(2026, 11, 24)
    assert json.loads(r["topics"])[0]["topic"] == "Economic Development"
    assert json.loads(r["raw"])["meeting_id"] == m["meeting_id"]


def test_meeting_record_needs_ids():
    assert meeting_record({"title": "x"}) is None
    assert meeting_record({"meeting_id": "m"}, government_id="g")["government_id"] == "g"


def test_government_record_coordinates():
    g = {"government_id": "a-b", "name": "A, B", "location": {"type": "Point", "coordinates": [-87.5, 33.2]}}
    r = government_record(g)
    assert (r["longitude"], r["latitude"]) == (-87.5, 33.2)


def test_reduce_transcript_drops_speaker_names():
    raw = {
        "text": " Hello. ",
        "speaker_names": {"1": "Jane Resident"},
        "segments": [
            {"start": 0.0, "end": 1.0, "text": " Hello.", "speaker": 1, "no_speech_prob": 0.0},
            {"start": 1.0, "end": 2.0, "text": "  ", "speaker": 2},
        ],
    }
    out = reduce_transcript(raw)
    assert out == {"text": "Hello.", "segments": [{"start": 0.0, "end": 1.0, "speaker": "Speaker 1", "text": "Hello."}]}
    assert "Jane" not in json.dumps(out)


def test_meeting_page_url():
    assert meeting_page_url("abc") == "https://www.openpublica.com/meetings/abc"


def test_nul_characters_are_dropped():
    r = meeting_record({"meeting_id": "m", "government_id": "g", "summary": "a\x00b", "topics": [{"topic": "x\x00"}]})
    assert r["summary"] == "ab"
    assert "\\u0000" not in r["raw"] and "\\u0000" not in r["topics"]


def test_403_stops():
    from ingestion.openpublica.client import OpenPublicaBlocked

    client, _ = _client([_Resp(403)], [])
    with pytest.raises(OpenPublicaBlocked):
        client.get_json("https://api.openpublica.com/v1/stats")


def test_transcript_fetch_refuses_other_hosts():
    client, http = _client([], [])
    with pytest.raises(ValueError):
        client.fetch_transcript("https://evil.example.com/t.json")
    assert http.calls == []


class _Engine:
    def __init__(self):
        self.rows = []

    def begin(self):
        eng = self

        class _Ctx:
            def __enter__(self_inner):
                return self_inner

            def __exit__(self_inner, *a):
                return False

            def execute(self_inner, stmt, params=None):
                eng.rows.append(params)

        return _Ctx()


def test_load_transcripts_writes_cache_without_names(tmp_path, monkeypatch):
    import gzip as _gz

    import ingestion.openpublica.load as load_mod

    monkeypatch.setattr(load_mod, "CACHE_DIR", tmp_path)
    raw = {"speaker_names": {"0": "Pat Resident"}, "metadata": {"uploader": "x"},
           "segments": [{"start": 1, "end": 2.5, "speaker": 0, "text": "Hi there"}]}
    client, _ = _client([_Resp(200, raw)], [])
    eng = _Engine()
    url = "https://openpublica.s3.us-west-2.amazonaws.com/transcriptions/a.json"
    n = load_mod.load_transcripts(client, eng, [("m1", url), ("m2", "https://evil.example.com/t.json")],
                                  min_free_gb=1, free_gb=lambda: 100.0)
    assert n == 2
    assert eng.rows[0]["status"] == "ok" and eng.rows[0]["segment_count"] == 1
    assert eng.rows[0]["last_end_seconds"] == 2.5
    assert eng.rows[1]["status"] == "skipped_host"
    with _gz.open(tmp_path / "m1.json.gz", "rt") as fh:
        cached = fh.read()
    assert "Pat" not in cached and "uploader" not in cached and "Speaker 0" in cached
    # Bronze keeps the whole response verbatim (#2295); only the cache the API reads leaves names out.
    assert json.loads(eng.rows[0]["raw"]) == raw
    assert json.loads(eng.rows[0]["speaker_names"]) == {"0": "Pat Resident"}
    assert json.loads(eng.rows[0]["metadata"]) == {"uploader": "x"}
    assert eng.rows[1]["raw"] is None


def test_transcript_record_keeps_raw_minus_nul_only():
    import ingestion.openpublica.load as load_mod

    raw = {"text": "a\x00b", "segments": [{"id": 7, "no_speech_prob": 0.2, "speaker": 1, "text": "ab"}],
           "speaker_names": {"1": "Sam Person"}, "metadata": {"model": "whisper"}}
    rec = load_mod.transcript_record("m", reduce_transcript(raw), "m.json.gz", raw)
    stored = json.loads(rec["raw"])
    assert stored["text"] == "ab" and stored["segments"][0]["no_speech_prob"] == 0.2
    assert stored["speaker_names"] == {"1": "Sam Person"} and json.loads(rec["metadata"]) == {"model": "whisper"}


def test_backfill_selects_stored_rows_without_raw_after_new_ones():
    import ingestion.openpublica.load as load_mod

    class _Conn:
        sql = ""

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, stmt):
            _Conn.sql = str(stmt)
            return []

    class _E:
        def connect(self):
            return _Conn()

    load_mod.transcripts_to_fetch(_E(), None)
    assert "t.raw IS NULL" not in _Conn.sql
    load_mod.transcripts_to_fetch(_E(), None, backfill_raw=True)
    assert "t.raw IS NULL" in _Conn.sql and "ORDER BY (t.meeting_id IS NOT NULL)" in _Conn.sql


def test_load_transcripts_stops_on_low_disk(tmp_path, monkeypatch):
    import ingestion.openpublica.load as load_mod

    monkeypatch.setattr(load_mod, "CACHE_DIR", tmp_path)
    client, http = _client([], [])
    eng = _Engine()
    n = load_mod.load_transcripts(client, eng, [("m1", "https://api.openpublica.com/t.json")],
                                  min_free_gb=15, free_gb=lambda: 3.0)
    assert n == 0 and http.calls == []


def test_bootstrap_skips_existing_columns_and_retries_lock_timeouts(monkeypatch):
    import ingestion.openpublica.load as load_mod
    from sqlalchemy.exc import OperationalError

    monkeypatch.setattr(load_mod, "DDL", (
        "ALTER TABLE bronze.t ADD COLUMN IF NOT EXISTS a TEXT",
        "ALTER TABLE bronze.t ADD COLUMN IF NOT EXISTS b TEXT",
    ))
    executed, fails = [], {"b": 1}

    class _Res:
        def __init__(self, row):
            self.row = row

        def first(self):
            return self.row

    class _Conn:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, stmt, params=None):
            sql = str(stmt)
            if "information_schema" in sql:
                return _Res((1,) if params["c"] == "a" else None)
            if "ADD COLUMN" in sql and fails["b"]:
                fails["b"] -= 1
                raise OperationalError(sql, {}, Exception("canceling statement due to lock timeout"))
            executed.append(sql)
            return _Res(None)

    class _E:
        def begin(self):
            return _Conn()

    slept = []
    load_mod.bootstrap(_E(), sleep=slept.append)
    assert not any("ADD COLUMN IF NOT EXISTS a" in s for s in executed)  # existing column: no lock taken
    assert any("ADD COLUMN IF NOT EXISTS b" in s for s in executed) and slept == [30]


def test_nan_in_a_response_is_stored_as_null():
    import ingestion.openpublica.load as load_mod

    raw = {"segments": [{"speaker": 0, "text": "Hi", "avg_logprob": float("nan"), "temperature": 1.0}],
           "metadata": {"x": float("inf")}}
    rec = load_mod.transcript_record("m", reduce_transcript(raw), "m.json.gz", raw)
    assert "NaN" not in rec["raw"] and "Infinity" not in rec["raw"]
    stored = json.loads(rec["raw"])
    assert stored["segments"][0]["avg_logprob"] is None and stored["segments"][0]["temperature"] == 1.0
    assert json.loads(rec["metadata"]) == {"x": None}


def _nightly(monkeypatch, *, meetings=None, done=2, todo=2):
    """Run ``nightly`` with the network and database steps replaced; returns (exit code, what was called)."""
    import ingestion.openpublica.load as load_mod

    calls = {}
    counts = iter([(100, 50), (103, 52)])
    monkeypatch.setattr(load_mod, "held_counts", lambda e: next(counts))
    monkeypatch.setattr(load_mod, "load_governments", lambda c, e: 3)
    monkeypatch.setattr(load_mod, "governments_to_fetch", lambda e, days, only, limit: calls.update(days=days) or ["a"])

    def _meetings(client, engine, gids, since=None, failed=None):
        calls["since"] = since
        if meetings:
            meetings(failed)
        return 1

    monkeypatch.setattr(load_mod, "load_meetings", _meetings)
    monkeypatch.setattr(load_mod, "transcripts_to_fetch", lambda e, limit: [("m", "u")] * todo)
    monkeypatch.setattr(load_mod, "load_transcripts", lambda c, e, t, gb: calls.update(free=gb) or done)
    client, _ = _client([], [])
    return load_mod.nightly(client, object(), 45, 15.0, today=date(2026, 12, 16)), calls


def test_nightly_looks_back_over_every_government(monkeypatch):
    code, calls = _nightly(monkeypatch)
    assert code == 0
    assert calls == {"days": 0, "since": "2026-11-01", "free": 15.0}


def test_nightly_fails_when_it_stops_early(monkeypatch):
    assert _nightly(monkeypatch, done=1, todo=2)[0] == 1


def test_nightly_fails_when_blocked(monkeypatch):
    def _blocked(failed):
        raise OpenPublicaBlocked("HTTP 403")

    assert _nightly(monkeypatch, meetings=_blocked)[0] == 1


def test_nightly_allows_a_few_failed_governments_only(monkeypatch):
    import ingestion.openpublica.load as load_mod

    assert _nightly(monkeypatch, meetings=lambda f: f.append("a"))[0] == 0
    many = ["x"] * (load_mod.NIGHTLY_MAX_FAILED + 1)
    assert _nightly(monkeypatch, meetings=lambda f: f.extend(many))[0] == 1


def test_load_meetings_goes_on_after_a_failed_government_only_when_asked():
    import httpx
    import ingestion.openpublica.load as load_mod

    class _C:
        requests = 0

        def iter_meetings(self, gid, since):
            if gid == "bad":
                raise httpx.ReadTimeout("slow")
            return iter([])

    failed: list[str] = []
    load_mod.load_meetings(_C(), None, ["bad", "good"], failed=failed)
    assert failed == ["bad"]
    with pytest.raises(httpx.ReadTimeout):
        load_mod.load_meetings(_C(), None, ["bad"])


@pytest.mark.parametrize("argv", [["--nightly", "--transcripts"], ["--nightly", "--dry-run"], ["--nightly", "--since-days", "0"], []])
def test_nightly_runs_on_its_own(argv):
    import ingestion.openpublica.load as load_mod

    with pytest.raises(SystemExit):
        load_mod.main(argv)
