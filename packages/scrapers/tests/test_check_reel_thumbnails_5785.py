"""YouTube Reels thumbnail availability checker (#5785). No network, no DB."""

from __future__ import annotations

import struct
from typing import Any

import httpx
from scrapers.youtube import check_reel_thumbnails as crt


def _fake_jpeg(width: int, height: int) -> bytes:
    """Minimal JPEG byte stream containing an SOF0 frame header with the given width and height."""
    sof0_payload = struct.pack(">BHHB", 8, height, width, 3) + b"\x01\x11\x00\x02\x11\x00\x03\x11\x00"
    return b"\xff\xd8\xff\xc0" + struct.pack(">H", len(sof0_payload) + 2) + sof0_payload + b"\xff\xd9"


def test_classify_thumbnail_detects_404_and_120x90_placeholder_but_keeps_real_still() -> None:
    assert crt.classify_thumbnail_response(404, b"") == (True, "http_404")
    assert crt.classify_thumbnail_response(200, _fake_jpeg(120, 90)) == (True, "placeholder_120x90")
    assert crt.classify_thumbnail_response(200, _fake_jpeg(480, 360)) == (False, "ok")
    # Transient rate-limit or server error is never treated as permanently gone.
    assert crt.classify_thumbnail_response(503, b"") == (False, "http_503")
    assert crt.classify_thumbnail_response(429, b"") == (False, "http_429")


def test_run_check_records_only_gone_videos_and_respects_dry_run() -> None:
    responses = {
        "PhZMyx_n3fE": httpx.Response(404),
        "placeholder": httpx.Response(200, content=_fake_jpeg(120, 90)),
        "goodvideo01": httpx.Response(200, content=_fake_jpeg(480, 360)),
    }

    def handler(request: httpx.Request) -> httpx.Response:
        vid = request.url.path.split("/")[2]
        return responses[vid]

    saved: list[dict[str, Any]] = []
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        dry = crt.run_check(list(responses), client=client, save=saved.append, dry_run=True, min_interval=0)
        assert dry["checked"] == 3 and dry["gone"] == 2 and saved == []

        live = crt.run_check(list(responses), client=client, save=saved.append, dry_run=False, min_interval=0)
        assert live["checked"] == 3 and live["gone"] == 2
        assert [(r["video_id"], r["reason"]) for r in saved] == [
            ("PhZMyx_n3fE", "http_404"),
            ("placeholder", "placeholder_120x90"),
            ("goodvideo01", "ok"),
        ]
        assert [r["gone"] for r in saved] == [True, True, False]  # a good answer is kept too, so the next run goes on


def test_a_refusal_stops_the_run_and_keeps_what_was_found() -> None:
    asked: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        vid = request.url.path.split("/")[2]
        asked.append(vid)
        return httpx.Response(429 if vid == "refused0001" else 404)

    saved: list[dict[str, Any]] = []
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        out = crt.run_check(["gone0000001", "refused0001", "notasked001"], client=client, save=saved.append, min_interval=0)
    assert asked == ["gone0000001", "refused0001"]
    assert out["refused"] == 429 and [r["video_id"] for r in saved] == ["gone0000001"]


def test_a_run_waits_a_second_between_requests_by_default() -> None:
    assert crt.build_parser().parse_args([]).min_interval >= 1.0


def test_a_server_error_is_not_kept_as_an_answer() -> None:
    saved: list[dict[str, Any]] = []
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(503))) as client:
        out = crt.run_check(["goodvideo01"], client=client, save=saved.append, min_interval=0)
    assert saved == [] and out["gone"] == 0
