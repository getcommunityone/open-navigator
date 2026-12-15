"""The OpenPublica audio download survives a host's 5xx, downloads a video file before extracting its audio, keeps the
disk margin, and one meeting's failed download never ends the batch (#3552). Mocked httpx transports: no network."""

from __future__ import annotations

import argparse
import json

import httpx
import pytest
from llm.gemini import audio_extract as ae
from llm.gemini import failures as fail
from llm.gemini import keys
from llm.gemini import openpublica_audio as oa

ITEM = "openpublica-vermillion-south_dakota-apc18OtujvM"
BODY = b"\x00recording\x01" * 50


@pytest.fixture(autouse=True)
def _quiet(tmp_path, monkeypatch):
    sleeps: list[float] = []
    monkeypatch.setattr(oa.time, "sleep", lambda s: sleeps.append(s))
    # plenty of disk, unless a test says otherwise
    monkeypatch.setattr(oa, "free_bytes", lambda path: 10**12)
    monkeypatch.setattr(oa, "probe_seconds", lambda path: None)
    return sleeps


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)


def _ok(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, content=BODY, headers={"content-type": "video/mp4"})


def test_a_502_then_200_is_downloaded_after_one_wait(tmp_path, _quiet):
    seen = []

    def handler(request):
        seen.append(request.url.path)
        return (
            httpx.Response(502, text="Bad Gateway") if len(seen) == 1 else _ok(request)
        )

    out = oa._stream_to(
        _client(handler),
        f"https://archive.org/download/{ITEM}/a.mp3",
        tmp_path / "a.mp3",
    )
    assert out.read_bytes() == BODY
    assert len(seen) == 2 and _quiet == [oa.SERVER_ERROR_WAITS_S[0]]


def test_get_retries_a_5xx_too(tmp_path, _quiet):
    answers = iter(
        [
            httpx.Response(503),
            httpx.Response(504),
            httpx.Response(200, json={"files": []}),
        ]
    )
    resp = oa._get(
        _client(lambda r: next(answers)), f"https://archive.org/metadata/{ITEM}"
    )
    assert resp.status_code == 200 and _quiet == list(oa.SERVER_ERROR_WAITS_S[:2])


def test_a_persistent_502_raises_a_readable_error_classed_media(tmp_path, _quiet):
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(502, text="Bad Gateway")

    with pytest.raises(httpx.HTTPStatusError) as got:
        oa._stream_to(
            _client(handler),
            f"https://archive.org/download/{ITEM}/a.mp3",
            tmp_path / "a.mp3",
        )
    assert len(calls) == 1 + oa.SERVER_ERROR_RETRIES
    assert (
        got.value.response.text == "Bad Gateway"
    )  # read before raising: no ResponseNotRead in the handler
    assert ae._exc_class(got.value) == fail.MEDIA


def test_exc_class_never_raises_on_an_unread_streamed_response():
    req = httpx.Request(
        "GET", "https://generativelanguage.googleapis.com/v1beta/interactions"
    )
    resp = httpx.Response(503, request=req, stream=httpx.ByteStream(b"{}"))
    err = httpx.HTTPStatusError("503", request=req, response=resp)
    assert ae._exc_class(err) == fail.UNAVAILABLE


def test_a_403_still_stops_without_a_retry(tmp_path, _quiet):
    with pytest.raises(oa.DownloadRefused):
        oa._stream_to(
            _client(lambda r: httpx.Response(403)),
            "https://archive.org/download/x/a.mp3",
            tmp_path / "a",
        )
    assert _quiet == []


def test_an_archive_original_with_no_audio_derivative_is_downloaded_then_extracted(
    tmp_path, monkeypatch
):
    files = [
        {
            "name": "apc18OtujvM.mp4",
            "format": "MPEG4",
            "size": str(len(BODY)),
            "length": "60",
        }
    ]
    paths = []

    def handler(request):
        paths.append(request.url.path)
        if request.url.path.startswith("/metadata/"):
            return httpx.Response(200, json={"files": files})
        return _ok(request)

    def no_stream(url, dest):
        raise AssertionError("an archive.org file must not be streamed through ffmpeg")

    extracted = []

    def fake_local_audio(src, dest):
        extracted.append(src.read_bytes())
        dest.write_bytes(b"mp3")
        return dest

    monkeypatch.setattr(oa, "audio_from_url", no_stream)
    monkeypatch.setattr(oa, "local_audio", fake_local_audio)
    work = tmp_path / "work"
    out = oa.download_audio(
        f"https://archive.org/download/{ITEM}/apc18OtujvM.mp4",
        work,
        client=_client(handler),
    )
    assert out == work / "audio.mp3" and out.read_bytes() == b"mp3"
    assert extracted == [BODY]
    # the video is deleted
    assert sorted(p.name for p in work.iterdir()) == ["audio.mp3"]
    assert paths == [f"/metadata/{ITEM}", f"/download/{ITEM}/apc18OtujvM.mp4"]


def test_direct_files_download_and_streams_go_through_ffmpeg(tmp_path, monkeypatch):
    assert oa.is_direct_media_url("https://city.gov/video/meeting.MP4?x=1")
    assert oa.is_direct_media_url("https://city.gov/a.m4a")
    assert not oa.is_direct_media_url("https://city.granicus.com/live/playlist.m3u8")
    assert not oa.is_direct_media_url(
        "https://city.granicus.com/MediaPlayer.php?clip_id=1"
    )

    def fake_local_audio(src, dest):
        dest.write_bytes(b"mp3")
        return dest

    streamed = []

    def fake_stream(url, dest):
        streamed.append(url)
        dest.write_bytes(b"s")
        return dest

    monkeypatch.setattr(oa, "local_audio", fake_local_audio)
    monkeypatch.setattr(oa, "audio_from_url", fake_stream)
    out = oa.download_audio(
        "https://city.gov/video/meeting.mp4", tmp_path / "a", client=_client(_ok)
    )
    assert out.read_bytes() == b"mp3" and streamed == []

    hls = httpx.Response(
        200,
        headers={"content-type": "application/vnd.apple.mpegurl"},
        content=b"#EXTM3U",
    )
    oa.download_audio(
        "https://city.granicus.com/live/playlist.m3u8",
        tmp_path / "b",
        client=_client(lambda r: hls),
    )
    assert streamed == ["https://city.granicus.com/live/playlist.m3u8"]


def test_the_disk_guard_refuses_before_any_request(tmp_path, monkeypatch):
    monkeypatch.setattr(oa, "free_bytes", lambda path: oa.MIN_FREE_BYTES + 100)
    calls = []

    def handler(request):
        calls.append(1)
        return _ok(request)

    with pytest.raises(oa.DiskSpaceLow):
        oa.download_and_extract(
            _client(handler), "https://city.gov/m.mp4", tmp_path, size=1_200_000_000
        )
    assert calls == []
    # with no listed size, the length the host announces is checked before a byte is written
    big = httpx.Response(200, headers={"content-length": str(10**9)}, content=b"")
    with pytest.raises(oa.DiskSpaceLow):
        oa._stream_to(
            _client(lambda r: big), "https://city.gov/m.mp4", tmp_path / "m.mp4"
        )
    assert (tmp_path / "m.mp4").stat().st_size == 0


# --- the batch ------------------------------------------------------------------------------------------------------


def test_one_meetings_failed_download_never_ends_the_batch(tmp_path, monkeypatch):
    from llm.claude import meeting_pass2 as p2

    monkeypatch.setenv("OPEN_NAVIGATOR_ROOT", str(tmp_path))
    monkeypatch.setenv("GEMINI_KEY_STATE_FILE", str(tmp_path / "key_state.json"))
    monkeypatch.setenv("LLM_USAGE_LOG_DIR", str(tmp_path / "usage"))
    for i in range(1, 11):
        monkeypatch.delenv(f"GEMINI_API_KEY_{i}", raising=False)
        monkeypatch.delenv(f"GEMINI_KEY_TIER_{i}", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY_8", "test-key")
    monkeypatch.setenv("GEMINI_KEY_TIER_8", "free")
    keys.reset_for_tests()
    monkeypatch.setattr(p2, "estimate_usd", lambda *a, **k: 0.0)

    tried = []

    def fake_transcribe(ns):
        tried.append(ns.video_id)
        # m0: archive.org answers 502 every time, and the real download code raises
        if ns.video_id == "m0":
            client = _client(lambda r: httpx.Response(502, text="Bad Gateway"))
            oa.download_audio(ns.media_url, tmp_path / "dl", client=client)
        if ns.video_id == "m1":
            raise OSError(28, "No space left on device")
        raise oa.DiskSpaceLow("not downloading")

    monkeypatch.setattr(ae, "run_transcribe", fake_transcribe)
    meetings = [
        {
            "video_id": f"m{i}",
            "place": "Vermillion",
            "state": "SD",
            "date": "2026-06-08",
            "minutes": 30,
            "media_url": f"https://archive.org/download/{ITEM}/apc18OtujvM.mp4",
        }
        for i in range(3)
    ]
    mpath = tmp_path / "meetings.json"
    mpath.write_text(json.dumps(meetings))
    out = tmp_path / "progress.json"
    ns = argparse.Namespace(
        meetings=str(mpath), out=str(out), key="GEMINI_API_KEY_8", cap_usd=10.0
    )
    try:
        assert ae.run_batch(ns) == 0
    finally:
        keys.reset_for_tests()
    assert tried == ["m0", "m1", "m2"]
    rows = json.loads(out.read_text())
    assert [(r["video_id"], r["status"], r["failure_class"]) for r in rows] == [
        ("m0", "transcribe_failed_9", fail.MEDIA),
        ("m1", "transcribe_failed_9", fail.MEDIA),
        ("m2", "transcribe_failed_9", fail.MEDIA),
    ]
