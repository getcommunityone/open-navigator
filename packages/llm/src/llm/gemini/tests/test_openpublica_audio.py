"""Offline tests for Pass 1 on OpenPublica recordings (#3217): polite download, slicing, Files API upload and
cleanup, the cap at the audio rate, the duplicate rule, and the YouTube path left as it was. No paid call is made:
Gemini is faked, and the only audio is a 3-second local tone."""

import argparse
import json
import shutil
from pathlib import Path
from unittest.mock import DEFAULT, Mock

import httpx
import pytest
from llm.gemini import audio_extract as ae
from llm.gemini import keys
from llm.gemini import openpublica_audio as op


@pytest.fixture(autouse=True)
def _keys_present(tmp_path, monkeypatch):
    """Give each fake Gemini session its own quota state and usage logs."""
    monkeypatch.setenv(keys.STATE_FILE_ENV, str(tmp_path / "key_state.json"))
    monkeypatch.setenv("LLM_USAGE_LOG_DIR", str(tmp_path / "usage"))
    keys.reset_for_tests()
    monkeypatch.setattr(ae, "_api_keys", lambda: [("GEMINI_API_KEY_1", "k"), ("GEMINI_API_KEY_8", "k")])
    # a key tagged free bills nothing, so the cap tests below need the keys untagged whatever a loaded .env says
    for n in (1, 8):
        monkeypatch.delenv(f"GEMINI_KEY_TIER_{n}", raising=False)
    # the 20 GB free-disk guard (#3552) is tested on its own; a small CI disk must not fail these downloads
    monkeypatch.setattr(op, "free_bytes", lambda path: 10**12)
    yield
    keys.reset_for_tests()


FIXTURE = Path(__file__).parent / "fixtures" / "tone-3s.mp3"
HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
ITEM = "openpublica-pelham-alabama-civicclerk-pelhamal-3397"
MEDIA = f"https://archive.org/download/{ITEM}/civicclerk-pelhamal-3397.mp4"


# --- download -------------------------------------------------------------------------------------------------------


def test_archive_identifier_and_audio_pick():
    assert op.archive_identifier(MEDIA) == ITEM
    assert op.archive_identifier(f"https://archive.org/details/{ITEM}") == ITEM
    assert (
        op.archive_identifier(f"https://evilarchive.org/download/{ITEM}/x.mp4") is None
    )
    assert (
        op.archive_identifier(f"https://archive.org.example.com/download/{ITEM}/x.mp4")
        is None
    )
    assert (
        op.archive_identifier(
            "https://bhamal.granicus.com/DownloadFile.php?view_id=2&clip_id=1935"
        )
        is None
    )
    files = [
        {"name": "a.mp4", "format": "MPEG4", "size": "973357368"},
        {"name": "a.ia.mp4", "format": "h.264 IA", "size": "973357368"},
        {"name": "a.mp3", "format": "MP3", "size": "35596643"},
        {"name": "a_64kb.mp3", "format": "64Kbps MP3", "size": "12000000"},
    ]
    assert (
        op.pick_audio_file(files)["name"] == "a_64kb.mp3"
    )  # the smallest audio-only file
    assert op.pick_audio_file(files[:2]) is None


def _client(handler):
    return httpx.Client(
        transport=httpx.MockTransport(handler), headers={"User-Agent": op.USER_AGENT}
    )


def test_download_takes_the_mp3_derivative_and_identifies_itself(tmp_path):
    seen = []

    def handler(req):
        seen.append((str(req.url), req.headers["user-agent"]))
        if req.url.path == f"/metadata/{ITEM}":
            return httpx.Response(
                200,
                json={
                    "files": [
                        {"name": "x.mp4", "format": "MPEG4", "size": "9"},
                        {"name": "x.mp3", "format": "MP3", "size": "3"},
                    ]
                },
            )
        assert req.url.path == f"/download/{ITEM}/x.mp3"
        return httpx.Response(200, content=b"ID3audio")

    path = op.download_audio(MEDIA, tmp_path, client=_client(handler))
    assert path.read_bytes() == b"ID3audio" and path.suffix == ".mp3"
    assert [u for u, _ in seen] == [
        f"https://archive.org/metadata/{ITEM}",
        f"https://archive.org/download/{ITEM}/x.mp3",
    ]
    assert all(
        ua.startswith("open-navigator") for _, ua in seen
    )  # one request at a time, under our name


def test_a_403_stops_and_a_second_429_stops(tmp_path, monkeypatch):
    monkeypatch.setattr(op.time, "sleep", lambda s: None)
    with pytest.raises(op.DownloadRefused):
        op.download_audio(
            MEDIA, tmp_path, client=_client(lambda req: httpx.Response(403))
        )
    calls = []

    def throttled(req):
        calls.append(1)
        return httpx.Response(429, headers={"retry-after": "5"})

    with pytest.raises(op.DownloadRefused):
        op.download_audio(MEDIA, tmp_path, client=_client(throttled))
    assert len(calls) == 2  # backed off once, then stopped: never retried harder


def test_the_government_recording_is_read_only_when_archive_org_has_no_copy(
    tmp_path, monkeypatch
):
    read = []
    monkeypatch.setattr(
        op, "audio_from_url", lambda url, dest: read.append(url) or dest
    )
    gov = "https://bhamal.granicus.com/DownloadFile.php?view_id=2&clip_id=1935"

    def handler(req):
        if req.url.host == "archive.org":
            return httpx.Response(404)  # no copy
        return httpx.Response(200, headers={"content-type": "video/mp4"}, content=b"")

    op.download_audio(MEDIA, tmp_path, fallback_url=gov, client=_client(handler))
    assert read == [gov]
    with pytest.raises(RuntimeError):  # no copy and no government recording
        op.download_audio(MEDIA, tmp_path, client=_client(handler))


def test_an_archive_org_error_is_not_read_as_no_copy(tmp_path, monkeypatch):
    monkeypatch.setattr(
        op,
        "audio_from_url",
        lambda url, dest: pytest.fail("no fallback on a server error"),
    )
    waits = []
    monkeypatch.setattr(op.time, "sleep", waits.append)
    with pytest.raises(httpx.HTTPStatusError):
        op.download_audio(
            MEDIA,
            tmp_path,
            fallback_url="https://x.gov/a.mp4",
            client=_client(lambda r: httpx.Response(503)),
        )
    assert waits == list(op.SERVER_ERROR_WAITS_S)  # tried again with growing waits first (#3552)


def test_ffmpeg_reads_only_a_recording_and_obeys_a_403(tmp_path, monkeypatch):
    monkeypatch.setattr(
        op, "audio_from_url", lambda url, dest: pytest.fail("ffmpeg must not read it")
    )
    page = "https://pelhamal.api.civicclerk.com/v1/EventsMedia/3397"
    html = _client(
        lambda r: httpx.Response(
            200, headers={"content-type": "text/html"}, content=b"<html>"
        )
    )
    with pytest.raises(RuntimeError, match="not a recording"):
        op.download_audio(page, tmp_path, client=html)
    with pytest.raises(op.DownloadRefused):
        op.download_audio(page, tmp_path, client=_client(lambda r: httpx.Response(403)))


@pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg not installed")
def test_slices_are_cut_from_the_local_fixture(tmp_path):
    assert op.probe_seconds(FIXTURE) == pytest.approx(3.0, abs=0.2)
    part = op.cut_slice(FIXTURE, 1, 3, tmp_path / "s.mp3")
    assert op.probe_seconds(part) == pytest.approx(2.0, abs=0.2)


# --- transcribe -----------------------------------------------------------------------------------------------------


class FakeFiles:
    """The Gemini Files API, faked: uploads are recorded, deletes too."""

    def __init__(self):
        self.uploaded, self.deleted = [], []

    def upload(self, *, file, config):
        assert config["mime_type"] == "audio/mp3" and Path(file).exists()
        name = f"files/f{len(self.uploaded) + 1}"
        self.uploaded.append(name)
        return argparse.Namespace(
            name=name,
            uri=f"https://generativelanguage.googleapis.com/v1beta/{name}",
            state="ACTIVE",
        )

    def get(self, *, name):
        raise AssertionError("already ACTIVE")

    def delete(self, *, name):
        self.deleted.append(name)


@pytest.mark.parametrize(
    "error", [httpx.RemoteProtocolError, httpx.ConnectTimeout, httpx.ReadTimeout]
)
def test_upload_recovers_from_a_dropped_connection(monkeypatch, error):
    files = FakeFiles()
    files.upload = Mock(wraps=files.upload, side_effect=[error("dropped"), DEFAULT])
    waits = []
    monkeypatch.setattr(op.time, "sleep", waits.append)

    name, uri = op.upload_audio("k", FIXTURE, files=files)
    assert files.uploaded == [name] and uri.endswith(name)
    assert files.upload.call_count == 2
    assert waits == [1]


def test_upload_stops_after_two_retries(monkeypatch):
    files = FakeFiles()
    files.upload = Mock(side_effect=httpx.RemoteProtocolError("disconnected"))
    waits = []
    monkeypatch.setattr(op.time, "sleep", waits.append)
    warning = Mock()
    monkeypatch.setattr(op.logger, "warning", warning)

    with pytest.raises(httpx.RemoteProtocolError, match="disconnected"):
        op.upload_audio("k", FIXTURE, files=files)
    assert files.upload.call_count == 3
    assert waits == [1, 2]
    assert warning.call_count == 2


def test_upload_does_not_retry_a_files_api_refusal(monkeypatch):
    from google.genai.errors import ClientError

    files = FakeFiles()
    files.upload = Mock(side_effect=ClientError(429, {"message": "rate limited"}))
    monkeypatch.setattr(op.time, "sleep", lambda s: pytest.fail("unexpected retry"))
    with pytest.raises(ClientError):
        op.upload_audio("k", FIXTURE, files=files)
    files.upload.assert_called_once()


class FakeGeminiAudio:
    def __init__(self, files):
        self.posts = []
        self.files = files

    def http(self, method, url, *, tries=4, before_retry=None, **kw):
        body = kw["json"]
        # the slice's upload is live while its request runs
        assert (
            body["input"][0]["uri"].endswith(self.files.uploaded[-1])
            and self.files.uploaded[-1] not in self.files.deleted
        )
        self.posts.append(body)
        return httpx.Response(
            200, json={"id": f"i{len(self.posts)}", "status": "in_progress"}
        )

    def poll(self, first, key, trace, **kw):
        return {
            "id": first["id"],
            "status": "completed",
            "usage": {
                "total_input_tokens": 1800 * 32 + 228,
                "input_tokens_by_modality": [
                    {"modality": "audio", "tokens": 1800 * 32},
                    {"modality": "text", "tokens": 228},
                ],
                "total_output_tokens": 9000,
                "total_thought_tokens": 0,
            },
            "steps": [
                {
                    "type": "model_output",
                    "content": [
                        {
                            "type": "text",
                            "text": "00:05 | S1 | official | - | Call to order.",
                        }
                    ],
                }
            ],
        }


def _media_env(monkeypatch, tmp_path, seconds=3600):
    files = FakeFiles()
    fake = FakeGeminiAudio(files)
    cache = tmp_path / "openpublica:abc"
    cache.mkdir()
    monkeypatch.setattr(ae, "_cache_dir", lambda vid: cache)
    monkeypatch.setattr(ae, "_api_keys", lambda: [("GEMINI_API_KEY_8", "k8")])
    monkeypatch.setattr(ae, "_http", fake.http)
    monkeypatch.setattr(ae, "_poll", fake.poll)
    monkeypatch.setattr("llm.usage.calls.record_llm_call", lambda **kw: None)

    def fake_download(url, dest, *, fallback_url=None):
        dest.mkdir(parents=True, exist_ok=True)
        return Path(shutil.copy(FIXTURE, dest / "source.mp3"))

    monkeypatch.setattr(op, "download_audio", fake_download)
    orig_init = op.MeetingAudio.__init__

    def init(self, media_url, work_dir, key, **kw):
        orig_init(
            self,
            media_url,
            work_dir,
            key,
            fallback_url=kw.get("fallback_url"),
            download=fake_download,
            files=files,
        )

    monkeypatch.setattr(op.MeetingAudio, "__init__", init)
    monkeypatch.setattr(
        op,
        "probe_seconds",
        lambda path: float(seconds) if path.name == "source.mp3" else None,
    )
    monkeypatch.setattr(
        op, "cut_slice", lambda src, start, end, dest: Path(shutil.copy(src, dest))
    )
    return fake, files, cache


def _media_ns(cap, minutes=50.0):
    return argparse.Namespace(
        video_id="openpublica:abc",
        minutes=minutes,
        slice_minutes=30,
        place="Pelham",
        state="AL",
        date="2026-02-16",
        roster=[],
        key="GEMINI_API_KEY_8",
        cap_usd=cap,
        spent_before_usd=0.0,
        media_url=MEDIA,
        fallback_url=None,
    )


def test_an_openpublica_meeting_is_sent_as_uploaded_audio_slices_and_cleaned_up(
    tmp_path, monkeypatch
):
    fake, files, cache = _media_env(monkeypatch, tmp_path, seconds=3600)
    ns = _media_ns(
        cap=10.0, minutes=50
    )  # the listed 50 minutes yield to the file's real 60
    assert ae.run_transcribe(ns) == 0
    assert len(fake.posts) == 2  # two 30-minute slices of the real length
    first = fake.posts[0]
    assert first["input"][0] == {
        "type": "audio",
        "uri": "https://generativelanguage.googleapis.com/v1beta/files/f1",
        "mime_type": "audio/mp3",
    }
    assert "processing" not in first["input"][0]
    assert first["input"][1]["text"] == ae.transcribe_prompt(
        "Pelham", "AL", "2026-02-16", [], 1800
    )  # the same prompt
    # the second slice's prompt lists the speakers the first one heard, as text (#3396)
    assert fake.posts[1]["input"][1]["text"] == ae.transcribe_prompt(
        "Pelham", "AL", "2026-02-16", [], 1800,
        earlier=['s1:S1 | official | - | last said: "Call to order."'],
    )
    assert ns.result["transcribe_prompt_version"] == ae.TRANSCRIBE_PROMPT_VERSION
    assert first["generation_config"][
        "max_output_tokens"
    ] == ae.slice_max_output_tokens(1800)
    assert (
        files.deleted == files.uploaded == ["files/f1", "files/f2"]
    )  # every upload deleted
    assert not (cache / "_audio").exists()  # and the local audio
    assert ns.result["complete"] and ns.result["media_url"] == MEDIA
    assert ns.result["diarization_route"] == "archive_audio"  # #3119
    assert ns.result["cost_usd"] == pytest.approx(
        2 * ae.gemini_usage_cost(fake.poll({"id": "x"}, "", None)["usage"]), abs=1e-4
    )
    # the slice replies are saved like YouTube's, so spent_on_disk counts them
    assert len(list(cache.glob("transcribe-*-raw.json"))) == 2
    lines = Path(ns.result["file"]).read_text().splitlines()
    assert [ln.split(" | ")[0] for ln in lines] == ["5", "1805"]


def test_the_audio_cap_uses_the_audio_rate_and_still_cleans_up(tmp_path, monkeypatch):
    fake, files, cache = _media_env(monkeypatch, tmp_path, seconds=3600)
    audio_worst = ae.slice_worst_usd(
        1800,
        ae.slice_max_output_tokens(1800),
        tokens_per_second=ae.AUDIO_TOKENS_PER_SECOND,
    )
    video_worst = ae.slice_worst_usd(1800, ae.slice_max_output_tokens(1800))
    assert audio_worst > video_worst
    ns = _media_ns(
        cap=(audio_worst + video_worst) / 2
    )  # enough at the video rate, not at the audio rate
    assert ae.run_transcribe(ns) == 4
    assert (
        fake.posts == [] and files.uploaded == []
    )  # nothing uploaded or sent past the cap
    assert not (cache / "_audio").exists()


def test_an_unresolved_slice_keeps_its_upload_and_a_finished_one_deletes_it(
    tmp_path, monkeypatch
):
    fake, files, cache = _media_env(monkeypatch, tmp_path, seconds=3600)
    calls = []

    def poll(first, key, trace, **kw):
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError(
                "still running"
            )  # the background request may still read its upload
        return fake.poll(first, key, trace)

    monkeypatch.setattr(ae, "_poll", poll)
    with pytest.raises(RuntimeError):
        ae.run_transcribe(_media_ns(cap=10.0, minutes=60))
    assert files.uploaded == ["files/f1", "files/f2"]
    assert files.deleted == [
        "files/f1"
    ]  # the unresolved one is kept; it expires on its own in 48 hours
    assert not (cache / "_audio").exists()  # the local audio goes either way
    # the request may have been billed: it stays counted on disk at its worst case
    assert len(list(cache.glob("*-pending.json"))) == 1


def test_a_rerun_with_every_slice_saved_downloads_nothing(tmp_path, monkeypatch):
    _fake, files, _cache = _media_env(monkeypatch, tmp_path, seconds=3600)
    assert ae.run_transcribe(_media_ns(cap=10.0, minutes=60)) == 0
    monkeypatch.setattr(
        op, "download_audio", lambda *a, **k: pytest.fail("nothing to download")
    )
    orig = op.MeetingAudio.__init__

    def init(self, media_url, work_dir, key, **kw):
        orig(self, media_url, work_dir, key, **{**kw, "download": op.download_audio})

    monkeypatch.setattr(op.MeetingAudio, "__init__", init)
    ns = _media_ns(cap=10.0, minutes=60)
    assert ae.run_transcribe(ns) == 0 and ns.result["complete"]
    assert len(files.uploaded) == 2  # nothing uploaded again


def test_a_refused_download_stops_the_batch(tmp_path, monkeypatch):
    from llm.claude import meeting_pass2 as p2

    root = tmp_path / "gemini_audio"
    root.mkdir()
    monkeypatch.setattr(ae, "_audio_root", lambda: root)
    monkeypatch.setattr(
        ae, "_cache_dir", lambda vid: (root / vid).mkdir(exist_ok=True) or root / vid
    )
    monkeypatch.setattr(p2, "estimate_usd", lambda *a, **k: 0.0)
    monkeypatch.setattr(ae, "spent_on_disk", lambda ids: 0.0)
    monkeypatch.setattr(ae, "pending_on_disk", lambda ids: 0.0)
    tried = []

    def refused(ns):
        tried.append(ns.video_id)
        raise op.DownloadRefused("403 from archive.org: stopping")

    monkeypatch.setattr(ae, "run_transcribe", refused)
    mpath = root / "m.json"
    mpath.write_text(
        json.dumps(
            [
                _m("openpublica:a", media_url=MEDIA),
                _m("openpublica:b", date="2026-07-07", media_url=MEDIA),
            ]
        )
    )
    out = root / "p.json"
    ns = argparse.Namespace(
        meetings=str(mpath), out=str(out), key="GEMINI_API_KEY_8", cap_usd=5.0
    )
    assert ae.run_batch(ns) == 1
    assert tried == ["openpublica:a"]  # never on to the next file on the same host
    assert json.loads(out.read_text())[0]["status"] == "download_refused"


def test_youtube_slices_are_sent_exactly_as_before(tmp_path, monkeypatch):
    """The YouTube path is unchanged: the same video block with its offsets, no download, no upload."""
    posts = []

    def http(method, url, **kw):
        posts.append(kw["json"])
        return httpx.Response(200, json={"id": "i1", "status": "in_progress"})

    monkeypatch.setattr(ae, "_cache_dir", lambda vid: tmp_path)
    monkeypatch.setattr(ae, "_api_keys", lambda: [("GEMINI_API_KEY_1", "k")])
    monkeypatch.setattr(ae, "_http", http)
    monkeypatch.setattr(ae, "_poll", FakeGeminiAudio(FakeFiles()).poll)
    monkeypatch.setattr("llm.usage.calls.record_llm_call", lambda **kw: None)
    monkeypatch.setattr(
        op,
        "download_audio",
        lambda *a, **k: pytest.fail("YouTube meetings download nothing"),
    )
    ns = argparse.Namespace(
        video_id="eNWbpVhnGDk",
        minutes=30,
        slice_minutes=30,
        place="Athens",
        state="AL",
        date="2026-04-27",
        roster=[],
        key="GEMINI_API_KEY_1",
        cap_usd=10.0,
        spent_before_usd=0.0,
    )
    assert ae.run_transcribe(ns) == 0
    assert posts == [
        {
            "model": ae.MODEL,
            "background": True,
            "generation_config": {
                "max_output_tokens": ae.slice_max_output_tokens(1800)
            },
            "input": [
                {
                    "type": "video",
                    "uri": "https://www.youtube.com/watch?v=eNWbpVhnGDk",
                    "processing": {
                        "type": "static",
                        "fps": ae.FPS,
                        "start_offset": "0s",
                        "end_offset": "1800s",
                    },
                },
                {
                    "type": "text",
                    "text": ae.transcribe_prompt(
                        "Athens", "AL", "2026-04-27", [], 1800
                    ),
                },
            ],
        }
    ]
    assert "media_url" not in ns.result
    assert ns.result["diarization_route"] == "youtube_url"  # #3119
    # and its worst case still uses the video rate
    assert ae.slice_worst_usd(1800, 32768) == ae.slice_worst_usd(
        1800, 32768, tokens_per_second=ae.VIDEO_TOKENS_PER_SECOND
    )


# --- the duplicate rule and the batch -------------------------------------------------------------------------------


def _m(vid, place="Birmingham", date="2026-04-28", **kw):
    return {
        "video_id": vid,
        "place": place,
        "state": "AL",
        "date": date,
        "minutes": 60,
        **kw,
    }


SPEECH = " ".join(
    f"item {i} the council will now consider resolution number {i} on the data center rezoning request"
    for i in range(80)
)
OTHER = " ".join(
    f"motion {i} to approve the minutes of the parks board and the library budget line {i * 7}"
    for i in range(80)
)


def test_dates_come_from_the_title_and_the_window_is_three_days():
    assert (
        op.title_date("Birmingham City Council Regular Meeting - April 28, 2026")
        == "2026-04-28"
    )
    assert (
        op.title_date("Huntsville City Council Regular Meeting \u2013 December 3, 2026")
        == "2026-12-03"
    )
    assert op.title_date("Work session") is None
    youtube = [
        _m(
            "ytNEAR00000", date="2026-03-04"
        ),  # a day off: OpenPublica's date is often wrong
        _m("ytFAR000000", date="2026-03-09"),
        _m("ytELSE00000", place="Homewood", date="2026-03-03"),
    ]
    near = op.window_matches(_m("openpublica:a", date="2026-03-03"), youtube)
    assert [y["video_id"] for y in near] == ["ytNEAR00000"]
    # a spoken or title date counts too
    alt = op.window_matches(
        _m("openpublica:b", date="2026-02-01", alt_dates=["2026-03-07"]), youtube
    )
    assert [y["video_id"] for y in alt] == ["ytNEAR00000", "ytFAR000000"]


def test_only_overlapping_speech_makes_a_duplicate(tmp_path):
    m = _m("openpublica:a", date="2026-04-28")
    same_day_other_meeting = _m("ytSAMEDAY00", date="2026-04-28")
    real_copy = _m("ytCOPY00000", date="2026-04-29")
    texts = {"ytSAMEDAY00": OTHER, "ytCOPY00000": SPEECH}
    check = op.duplicate_check(
        m, [same_day_other_meeting, real_copy], SPEECH, lambda y: texts[y["video_id"]]
    )
    assert check["decision"] == "duplicate" and check["youtube_id"] == "ytCOPY00000"
    assert [c["overlap"] for c in check["candidates"]] == [0.0, 1.0]
    # a same-day YouTube meeting whose lines differ is a different meeting: read it
    check = op.duplicate_check(
        m, [same_day_other_meeting], SPEECH, lambda y: texts[y["video_id"]]
    )
    assert check["decision"] == "unique"
    # no text to compare: unclear, never skipped on a date alone
    assert (
        op.duplicate_check(m, [real_copy], None, lambda y: SPEECH)["decision"]
        == "unclear"
    )
    assert op.duplicate_check(m, [], SPEECH, lambda y: SPEECH)["decision"] == "unique"


def test_read_youtube_meetings_counts_only_finished_reads(tmp_path):
    (tmp_path / "x-progress.json").write_text(
        json.dumps(
            [
                _m("ytREAD00000", status="passed"),
                _m("ytFAILED000", date="2026-06-09", status="transcribe_failed_9"),
                _m("openpublica:z", status="passed"),
            ]
        )
    )
    assert [y["video_id"] for y in op.read_youtube_meetings(tmp_path)] == [
        "ytREAD00000"
    ]


def test_the_guard_skips_proven_duplicates_and_reads_unclear_ones_last():
    meetings = [
        _m(
            "openpublica:dup",
            duplicate_check={"decision": "duplicate", "youtube_id": "ytREAD00000"},
        ),
        _m(
            "openpublica:unc", date="2026-06-09"
        ),  # a YouTube copy in the window, no evidence: unclear
        _m("openpublica:new", date="2026-07-07"),
        _m(
            "openpublica:ok", duplicate_check={"decision": "unique"}
        ),  # evidence beats the window
        _m("ytLIST00000", date="2026-06-10"),
    ]
    order, dropped, unclear = op.order_by_duplicate_guard(
        meetings, [_m("ytREAD00000", status="passed")]
    )
    assert [m["video_id"] for m in order] == [
        "openpublica:new",
        "openpublica:ok",
        "ytLIST00000",
        "openpublica:unc",
    ]
    assert [m["video_id"] for m in dropped] == ["openpublica:dup"]
    assert [m["video_id"] for m in unclear] == ["openpublica:unc"]
    assert unclear[0]["duplicate_check"]["youtube_id"] == "ytLIST00000"


def test_batch_skips_duplicates_and_hands_the_recording_to_transcribe(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(ae, "_api_keys", lambda: [("GEMINI_API_KEY_8", "k")])
    from llm.claude import meeting_pass2 as p2

    root = tmp_path / "gemini_audio"
    root.mkdir()
    (root / "old-progress.json").write_text(
        json.dumps([_m("ytREAD00000", status="passed")])
    )
    monkeypatch.setattr(ae, "_audio_root", lambda: root)
    monkeypatch.setattr(
        ae, "_cache_dir", lambda vid: (root / vid).mkdir(exist_ok=True) or root / vid
    )
    monkeypatch.setattr(p2, "estimate_usd", lambda *a, **k: 0.0)
    monkeypatch.setattr(ae, "spent_on_disk", lambda ids: 0.0)
    monkeypatch.setattr(ae, "pending_on_disk", lambda ids: 0.0)
    sent = []

    def fake_transcribe(ns):
        sent.append(
            (
                ns.video_id,
                getattr(ns, "media_url", None),
                getattr(ns, "fallback_url", None),
            )
        )
        ns.result = {"cost_usd": 0.0, "file": str(root / "t.txt")}
        return 0

    monkeypatch.setattr(ae, "run_transcribe", fake_transcribe)
    monkeypatch.setattr(ae, "run_compare", lambda ns: 0)
    monkeypatch.setattr(
        ae, "run_analyze", lambda ns: setattr(ns, "result", {"cost_usd": 0.0}) or 0
    )
    gov = "https://bhamal.granicus.com/DownloadFile.php?view_id=2&clip_id=1976"
    meetings = [
        _m(
            "openpublica:dup",
            media_url=MEDIA,
            duplicate_check={"decision": "duplicate", "youtube_id": "ytREAD00000"},
        ),
        _m(
            "openpublica:unc", date="2026-04-30", media_url=MEDIA
        ),  # near the read copy, no evidence
        _m("openpublica:new", date="2026-07-07", media_url=MEDIA, fallback_url=gov),
        _m("ytOTHER0000", place="Athens"),
    ]
    mpath = root / "op-meetings.json"
    mpath.write_text(json.dumps(meetings))
    out = root / "op-progress.json"
    ns = argparse.Namespace(
        meetings=str(mpath), out=str(out), key="GEMINI_API_KEY_8", cap_usd=5.0
    )
    assert ae.run_batch(ns) == 0
    assert sent == [
        ("openpublica:new", MEDIA, gov),
        ("ytOTHER0000", None, None),
        ("openpublica:unc", MEDIA, None),  # read last, when the cap allows
    ]
    rows = {r["video_id"]: r for r in json.loads(out.read_text())}
    assert rows["openpublica:dup"]["status"] == "skipped_duplicate"
    assert rows["openpublica:dup"]["duplicate_of"] == "ytREAD00000"
    assert rows["openpublica:new"]["status"] == "passed"


def test_meeting_entry_follows_the_contract():
    row = {
        "meeting_id": "6ade8a68328dc7b98fa7fb5a",
        "place": "Pelham",
        "state_code": "AL",
        "meeting_date": "2026-02-16",
        "duration_seconds": 2963.3,
        "video_url": MEDIA,
        "source_url": "https://pelhamal.api.civicclerk.com/v1/EventsMedia/3397",
    }
    assert op.meeting_entry(row) == {
        "video_id": "openpublica:6ade8a68328dc7b98fa7fb5a",
        "media_url": MEDIA,
        "place": "Pelham",
        "state": "AL",
        "date": "2026-02-16",
        "minutes": 50,
        "minutes_known": True,
        "fallback_url": "https://pelhamal.api.civicclerk.com/v1/EventsMedia/3397",
    }
    assert op.meeting_entry({**row, "video_url": None, "source_url": None}) is None
    titled = {
        **row,
        "title": "Pelham City Council - February 17, 2026",
        "spoken_meeting_date": "2026-02-16",
    }
    assert op.meeting_entry(titled)["alt_dates"] == ["2026-02-17"]
    rows = [
        {
            "video_id": "openpublica:a",
            "topic_id": 100001,
            "score": 1.0,
            "predicted": "read",
        },
        {
            "video_id": "openpublica:b",
            "topic_id": 100001,
            "score": 3.0,
            "predicted": "read",
        },
        {
            "video_id": "openpublica:c",
            "topic_id": 100001,
            "score": 9.0,
            "predicted": "skip",
        },
        {
            "video_id": "openpublica:d",
            "topic_id": 100010,
            "score": 9.0,
            "predicted": "read",
        },
        {
            "video_id": "ytXXXXXXXXX",
            "topic_id": 100001,
            "score": 9.0,
            "predicted": "read",
        },
    ]
    assert op.scored_openpublica_ids(rows, 100001) == ["b", "a"]


def test_the_gemini_client_outlives_its_files_module(monkeypatch):
    """#3222: a genai.Client closes itself when garbage-collected, so the files module must not outlive it alone."""
    import gc
    import weakref

    from google import genai

    class FakeClient:
        """Like genai.Client: its files module holds only a weak link back, and the client closes when collected."""

        def __init__(self, api_key):
            self.closed = False
            owner = weakref.ref(self)

            class Files:
                def upload(self, **kw):
                    c = owner()
                    if c is None or c.closed:
                        raise RuntimeError(
                            "Cannot send a request, as the client has been closed."
                        )
                    return "ok"

            self.files = Files()

    monkeypatch.setattr(genai, "Client", FakeClient)
    monkeypatch.setattr(op, "_CLIENTS", {}, raising=False)
    files = op._genai_files("k8")
    gc.collect()
    assert files.upload(file="x") == "ok"
    assert op._genai_files("k8") is files


# --- #3231: dropped downloads resume, and a short download never passes as the whole meeting ------------------------


class _Dropping(httpx.SyncByteStream):
    """A body that sends some bytes, then the connection drops."""

    def __init__(self, data):
        self.data = data

    def __iter__(self):
        yield self.data
        raise httpx.RemoteProtocolError(
            "peer closed connection without sending complete message body"
        )


def test_a_dropped_download_resumes_from_the_byte_it_reached(tmp_path, monkeypatch):
    monkeypatch.setattr(op.time, "sleep", lambda s: None)
    seen = []

    def handler(req):
        seen.append(req.headers.get("range"))
        if "range" not in req.headers:
            return httpx.Response(
                200, headers={"content-length": "10"}, stream=_Dropping(b"abcd")
            )
        assert req.headers["range"] == "bytes=4-"
        return httpx.Response(206, content=b"efghij")

    out = op._stream_to(
        _client(handler), "https://archive.org/download/x/x.mp3", tmp_path / "a.mp3"
    )
    assert out.read_bytes() == b"abcdefghij"
    assert seen == [None, "bytes=4-"]


def test_a_host_that_ignores_the_range_starts_the_file_over(tmp_path, monkeypatch):
    monkeypatch.setattr(op.time, "sleep", lambda s: None)
    calls = []

    def handler(req):
        calls.append(1)
        if len(calls) == 1:
            return httpx.Response(
                200, headers={"content-length": "6"}, stream=_Dropping(b"abc")
            )
        return httpx.Response(200, content=b"abcdef")

    out = op._stream_to(
        _client(handler), "https://archive.org/download/x/x.mp3", tmp_path / "a.mp3"
    )
    assert out.read_bytes() == b"abcdef"


def test_resumes_are_capped(tmp_path, monkeypatch):
    monkeypatch.setattr(op.time, "sleep", lambda s: None)
    calls = []

    def handler(req):
        calls.append(1)
        return httpx.Response(
            206 if "range" in req.headers else 200,
            headers={"content-length": "99"},
            stream=_Dropping(b"a"),
        )

    with pytest.raises(RuntimeError, match="download incomplete"):
        op._stream_to(
            _client(handler), "https://archive.org/download/x/x.mp3", tmp_path / "a.mp3"
        )
    assert len(calls) == 1 + op.MAX_RESUMES


def test_archive_lengths_parse():
    assert op.archive_length_seconds("2963.27") == pytest.approx(2963.27)
    assert op.archive_length_seconds("49:23") == 2963
    assert op.archive_length_seconds("1:02:03") == 3723
    assert (
        op.archive_length_seconds(None) is None
        and op.archive_length_seconds("n/a") is None
    )


def test_audio_shorter_than_archive_orgs_length_is_refused(tmp_path, monkeypatch):
    """The 12-11 Huntsville case: a 371-minute recording that came down as 20 minutes."""

    def handler(req):
        if req.url.path.startswith("/metadata/"):
            return httpx.Response(
                200,
                json={
                    "files": [
                        {
                            "name": "x.mp4",
                            "format": "MPEG4",
                            "size": "9",
                            "length": "22260.0",
                        },
                        {
                            "name": "x.mp3",
                            "format": "MP3",
                            "size": "3",
                            "length": "6:11:00",
                        },
                    ]
                },
            )
        return httpx.Response(200, content=b"ID3")

    monkeypatch.setattr(op, "probe_seconds", lambda path: 1199.0)
    with pytest.raises(RuntimeError, match="download incomplete"):
        op.download_audio(MEDIA, tmp_path, client=_client(handler))
    monkeypatch.setattr(op, "probe_seconds", lambda path: 22259.0)
    assert (
        op.download_audio(MEDIA, tmp_path, client=_client(handler)).name == "source.mp3"
    )


def test_a_listed_original_is_downloaded_and_its_short_output_is_refused(
    tmp_path, monkeypatch
):
    """An archive.org original with no audio derivative is downloaded and extracted locally, never streamed through
    ffmpeg (#3552); audio far shorter than archive.org's length still fails as incomplete (#3231)."""
    cmds = []
    monkeypatch.setattr(op, "_run", lambda cmd: cmds.append(list(cmd)))
    monkeypatch.setattr(op, "_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(op, "probe_seconds", lambda path: 1199.0)

    def handler(req):
        if req.url.path.startswith("/metadata/"):
            return httpx.Response(
                200,
                json={
                    "files": [
                        {
                            "name": "civicclerk-pelhamal-3397.mp4",
                            "format": "MPEG4",
                            "length": "22260",
                        }
                    ]
                },
            )
        return httpx.Response(200, headers={"content-type": "video/mp4"}, content=b"")

    with pytest.raises(RuntimeError, match="download incomplete"):
        op.download_audio(MEDIA, tmp_path, client=_client(handler))
    cmd = cmds[0]
    assert "-reconnect" not in cmd
    assert cmd[cmd.index("-i") + 1] == str(tmp_path / "download.mp4")
    assert not (tmp_path / "download.mp4").exists()  # the video is deleted


def test_ffmpeg_reconnects_when_it_reads_a_stream(tmp_path, monkeypatch):
    cmds = []
    monkeypatch.setattr(op, "_run", lambda cmd: cmds.append(list(cmd)))
    monkeypatch.setattr(op, "_ffmpeg", lambda: "ffmpeg")
    hls = httpx.Response(
        200, headers={"content-type": "application/vnd.apple.mpegurl"}, content=b""
    )
    op.download_audio(
        "https://pelhamal.granicus.com/live/playlist.m3u8",
        tmp_path,
        client=_client(lambda r: hls),
    )
    cmd = cmds[0]
    assert (
        cmd.index("-reconnect") < cmd.index("-i")
        and "-reconnect_on_network_error" in cmd
    )


def test_a_meeting_whose_audio_is_far_shorter_than_listed_is_not_transcribed(
    tmp_path, monkeypatch
):
    fake, files, cache = _media_env(monkeypatch, tmp_path, seconds=1199)
    wrapped = (
        op.MeetingAudio.__init__
    )  # _media_env's wrapper drops listed_seconds; keep it for this test

    def init(self, *a, **kw):
        wrapped(self, *a, **kw)
        self.listed_seconds = kw.get("listed_seconds")

    monkeypatch.setattr(op.MeetingAudio, "__init__", init)
    with pytest.raises(RuntimeError, match="download incomplete"):
        ae.run_transcribe(_media_ns(cap=10.0, minutes=371))
    assert fake.posts == [] and files.uploaded == []
    assert not (cache / "_audio").exists()


def test_check_size_refuses_only_a_listed_size_over_the_limit():
    op.check_size(None, 100)
    op.check_size(100, 100)
    op.check_size(10**12, None)
    with pytest.raises(op.TooLarge):
        op.check_size(101, 100)
