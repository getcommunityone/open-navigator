"""Which Reels videos YouTube plays on other sites, and archive.org's copies (#6010). No network, no DB; ids are stand-ins."""

from __future__ import annotations

from typing import Any

import httpx
import pytest
from scrapers.youtube import check_reel_embeds as cre


def _yt(vid: str, embeddable: bool | None = True, duration: str = "PT1H0M0S") -> dict[str, Any]:
    return {"id": vid, "status": {} if embeddable is None else {"embeddable": embeddable}, "contentDetails": {"duration": duration}}


def _item(vid: str, length: str = "3599.4", **over: Any) -> dict[str, Any]:
    files = [
        {"name": "Meeting 1.HD.mov", "length": length, "size": "900"},
        {"name": "Meeting 1.big.mp4", "length": length, "size": "800"},
        {"name": "Meeting 1.mp4", "length": length, "size": "400"},
    ]
    return {"metadata": {"identifier": f"town-{vid}", "youtube-id": vid}, "files": files, **over}


def _run(videos: dict[str, Any], items: dict[str, Any], saved: list, *, archive_status: int = 200, keys=("k1",), refused=()):
    asked: list[httpx.Request] = []

    def youtube(request: httpx.Request) -> httpx.Response:
        asked.append(request)
        if request.headers["X-goog-api-key"] in refused:
            return httpx.Response(403)
        ids = request.url.params["id"].split(",")
        return httpx.Response(200, json={"items": [videos[i] for i in ids if videos.get(i)]})

    def archive(request: httpx.Request) -> httpx.Response:
        if archive_status != 200:
            return httpx.Response(archive_status)
        if request.url.path == "/advancedsearch.php":
            docs = [{"identifier": f"town-{v}", "youtube-id": v} for v in items]
            return httpx.Response(200, json={"response": {"docs": docs}})
        return httpx.Response(200, json=items[request.url.path.removeprefix("/metadata/town-")])

    with httpx.Client(transport=httpx.MockTransport(youtube)) as yt, httpx.Client(transport=httpx.MockTransport(archive)) as ia:
        out = cre.run_check(
            list(videos), youtube=cre.YouTube(yt, keys), archive=cre.Archive(ia, min_interval=0), save=saved.append
        )
    return out, asked


def test_a_blocked_video_gets_its_copy_and_one_without_a_copy_says_so() -> None:
    saved: list[dict[str, Any]] = []
    videos = {"plays": _yt("plays"), "blocked": _yt("blocked", False), "nocopy": _yt("nocopy", False), "gone": None}
    out, _ = _run(videos, {"blocked": _item("blocked")}, saved)
    assert out["stopped"] is None
    assert {r["video_id"]: (r["embeddable"], r["reason"], r["archive_url"]) for r in saved} == {
        "plays": (True, "ok", None),
        "blocked": (False, "embedding_disabled", "https://archive.org/download/town-blocked/Meeting%201.mp4"),
        "nocopy": (False, "embedding_disabled", None),
        "gone": (False, "not_found", None),
    }


def test_an_answer_without_the_setting_is_not_a_block() -> None:
    assert cre.read_video("v", _yt("v", None))["embeddable"] is True


@pytest.mark.parametrize(
    "item",
    [
        _item("v", length="3897.9"),  # YouTube's video was trimmed after the copy was made: other seconds
        _item("v", length="3251"),
        _item("V"),  # a video id has capitals; archive.org's search ignores them
        _item("v", is_dark=True),
        {**_item("v"), "metadata": {"identifier": "x", "youtube-id": "v", "access-restricted-item": "true"}},
        {**_item("v"), "files": [{"name": "a.mp3", "length": "3600", "size": "5"}, {"name": "a.mp4"}]},
    ],
)
def test_a_copy_that_is_not_the_whole_open_recording_is_refused(item) -> None:
    assert cre.pick_copy("v", 3600, item) is None


def test_a_copy_is_refused_when_youtube_gives_no_length() -> None:
    assert cre.pick_copy("v", None, _item("v")) is None


def test_archive_org_refusing_saves_no_guess_about_blocked_videos() -> None:
    saved: list[dict[str, Any]] = []
    out, _ = _run({"plays": _yt("plays"), "blocked": _yt("blocked", False)}, {}, saved, archive_status=429)
    assert [r["video_id"] for r in saved] == ["plays"]
    assert "429" in out["stopped"]


def test_an_empty_answer_about_many_videos_marks_none_of_them_gone() -> None:
    saved: list[dict[str, Any]] = []
    out, _ = _run({f"v{i}": None for i in range(cre.EMPTY_BATCH_STOP)}, {}, saved)
    assert saved == [] and out["stopped"]


def test_the_next_key_is_asked_only_when_one_is_refused_and_no_key_is_in_an_address() -> None:
    saved: list[dict[str, Any]] = []
    _, asked = _run({"v": _yt("v")}, {}, saved, keys=("used-up", "good", "spare"), refused=("used-up",))
    assert [r.headers["X-goog-api-key"] for r in asked] == ["used-up", "good"]
    assert all("used-up" not in str(r.url) and "good" not in str(r.url) for r in asked)
    assert len(saved) == 1


@pytest.mark.parametrize(("iso", "seconds"), [("PT2H39M44S", 9584), ("P1DT2S", 86402), ("PT45S", 45), ("P0D", None), ("", None), (None, None)])
def test_lengths(iso, seconds) -> None:
    assert cre.iso_seconds(iso) == seconds
