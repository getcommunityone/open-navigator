"""The archive.org captions with their times: one request a meeting, best first, never lost (#5699). No network, no database."""

from __future__ import annotations

import gzip
import json

import httpx
import pytest
from ingestion.internet_archive import captions as cap

VTT = """WEBVTT
Kind: captions
Language: en

00:00:51.328 --> 00:00:52.018 align:start position:0%
the meeting will come to order

00:00:52.018 --> 00:00:52.812 align:start position:0%
the meeting will come to order
roll<00:00:52.323><c> call</c>

00:00:52.812 --> 00:00:52.843 align:start position:0%
roll call

01:02:03.500 --> 01:02:05.000
the motion carries
"""


def _client(handler, seen: list[str] | None = None) -> cap.PoliteClient:
    def wrapped(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request.url.path)
        return handler(request)

    return cap.PoliteClient(
        httpx.Client(transport=httpx.MockTransport(wrapped)),
        delay=0,
        sleep=lambda s: None,
    )


def test_segments_keep_each_line_once_with_the_time_it_is_said():
    segments = cap.parse_caption_segments(VTT)
    assert [s["text"] for s in segments] == [
        "the meeting will come to order",
        "roll call",
        "the motion carries",
    ]
    assert [s["start"] for s in segments] == [51.328, 52.018, 3723.5]
    assert segments[-1]["duration"] == 1.5
    # the plain text and the timed lines say the same thing
    text, cues = cap.parse_caption_text(VTT)
    assert text == "\n".join(s["text"] for s in segments) and cues == 4


def test_srt_with_minutes_only_or_a_comma_is_read():
    srt = "1\n00:00:01,500 --> 00:00:03,000\nGood evening.\n\n2\n01:05.250 --> 01:06.250\nThank you.\n"
    assert cap.parse_caption_segments(srt) == [
        {"text": "Good evening.", "start": 1.5, "duration": 1.5},
        {"text": "Thank you.", "start": 65.25, "duration": 1.0},
    ]


@pytest.mark.parametrize(
    ("name", "language"),
    [
        ("a.en.vtt", "en"),
        ("a.es.asr.srt", "es"),
        ("a.zh-Hans.vtt", "zh-Hans"),
        ("Meeting_12.17.vtt", None),
        (None, None),
    ],
)
def test_the_language_comes_from_the_file_name(name, language):
    assert cap.caption_language(name) == language


def test_a_mirrored_video_takes_one_request(tmp_path):
    seen: list[str] = []
    res = cap.fetch_one(
        _client(lambda r: httpx.Response(200, text=VTT), seen),
        "exct-Town_Council-abc",
        "x_1",
        tmp_path,
    )
    assert seen == ["/download/exct-Town_Council-abc/Town_Council-abc.en.vtt"]
    assert (
        res.caption_file == "Town_Council-abc.en.vtt"
        and res.error is None
        and res.cue_count == 4
    )
    with gzip.open(tmp_path / res.saved_path, "rt", encoding="utf-8") as fh:
        assert fh.read() == VTT


@pytest.mark.parametrize("missing", [httpx.Response(404), httpx.Response(200, text="")])
def test_another_name_is_looked_up_when_the_guess_is_not_there(tmp_path, missing):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/files"):
            return httpx.Response(
                200, json={"result": [{"name": "Town_Council.es.vtt"}]}
            )
        return (
            httpx.Response(200, text=VTT)
            if request.url.path.endswith(".es.vtt")
            else missing
        )

    res = cap.fetch_one(_client(handler), "exct-Town_Council", "x_1", tmp_path)
    assert res.caption_file == "Town_Council.es.vtt" and res.chars > 0


def test_an_item_without_captions_says_so(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/files"):
            return httpx.Response(200, json={"result": [{"name": "Town_Council.mp4"}]})
        return httpx.Response(404)

    res = cap.fetch_one(_client(handler), "exct-Town_Council", None, tmp_path)
    assert res.error == "no srt/vtt file listed" and res.saved_path is None


def _fetch(tmp_path, targets, handler, **kwargs):
    seen: list[str] = []
    out = cap.fetch_many(
        targets,
        tmp_path,
        client=_client(handler, seen),
        sleep=lambda s: None,
        free=kwargs.pop("free", lambda p: 100.0),
    )
    return out, seen


def test_a_run_goes_in_order_and_skips_what_it_already_asked_for(tmp_path):
    (tmp_path / "manifest.jsonl").write_text(
        '{"identifier":"a-1","chars":10}\n{"identifier":"a-2","chars":0,"error":"no srt/vtt file listed"}\n'
        '{"identifier":"a-3","chars":0,"error":null}\n'  # an empty answer is asked for again
    )
    targets = [("a-1", "p"), ("a-2", "p"), ("a-3", "p"), ("a-4", "q")]
    out, seen = _fetch(tmp_path, targets, lambda r: httpx.Response(200, text=VTT))
    assert [p.split("/")[2] for p in seen] == ["a-3", "a-4"] and (
        out.asked,
        out.with_text,
        out.stopped,
    ) == (2, 2, None)
    assert cap.read_manifest(tmp_path)["a-4"]["jurisdiction_id"] == "q"


@pytest.mark.parametrize("code", [403, 429])
def test_a_refusal_stops_the_run_at_once(tmp_path, code):
    out, seen = _fetch(
        tmp_path, [("a-1", None), ("a-2", None)], lambda r: httpx.Response(code)
    )
    assert len(seen) == 1 and out.asked == 0 and "refused" in out.stopped


def test_errors_are_asked_again_next_time_and_six_in_a_row_stop_the_run(tmp_path):
    out, seen = _fetch(
        tmp_path, [(f"a-{i}", None) for i in range(9)], lambda r: httpx.Response(504)
    )
    assert len(seen) == cap.MAX_ERRORS_IN_A_ROW and out.stopped == "6 errors in a row"
    assert cap.read_manifest(tmp_path) == {}


def test_a_second_run_asks_for_nothing_while_the_first_is_fetching(tmp_path):
    def answer(request):
        return httpx.Response(200, text=VTT)

    with cap.only_run(tmp_path) as mine:
        assert mine
        out, seen = _fetch(tmp_path, [("a-1", None)], answer)
        assert out.busy and seen == [] and out.stopped is None
    out, seen = _fetch(tmp_path, [("a-1", None)], answer)
    assert not out.busy and len(seen) == 1


def test_a_full_disk_stops_the_run_before_it_starts(tmp_path):
    out, seen = _fetch(
        tmp_path,
        [("a-1", None)],
        lambda r: httpx.Response(200, text=VTT),
        free=lambda p: 5.0,
    )
    assert seen == [] and "GB free" in out.stopped


def _save(folder, ident, body, **more):
    (folder / "raw_gz").mkdir(exist_ok=True)
    with gzip.open(folder / "raw_gz" / f"{ident}.vtt.gz", "wt", encoding="utf-8") as fh:
        fh.write(body)
    rec = {
        "identifier": ident,
        "caption_file": f"{ident}.en.vtt",
        "saved_path": f"raw_gz/{ident}.vtt.gz",
        "chars": 9,
        **more,
    }
    with (folder / "manifest.jsonl").open("a") as fh:
        fh.write(json.dumps(rec) + "\n")


def test_rows_carry_the_text_the_language_and_the_times(tmp_path):
    _save(tmp_path, "a-1", VTT.replace("motion", "mo\x00tion"))
    _save(tmp_path, "a-2", VTT)
    ((ident, _file, text, chars, cues, status, language, segments),) = cap.load_rows(
        tmp_path, skip=["a-2"]
    )
    assert (ident, chars, cues, status, language) == ("a-1", len(text), 4, "ok", "en")
    assert text.endswith("the motion carries") and json.loads(segments)[1] == {
        "text": "roll call",
        "start": 52.018,
        "duration": 0.794,
    }


def test_a_line_with_text_is_not_replaced_by_a_later_empty_one(tmp_path):
    _save(tmp_path, "a-1", VTT)
    with (tmp_path / "manifest.jsonl").open("a") as fh:
        fh.write(
            '{"identifier":"a-1","chars":0,"error":"404"}\n{"identifier":"a-9","chars"'
        )  # and a line cut short
    (row,) = cap.load_rows(tmp_path)
    assert row[5] == "ok"


def test_a_damaged_file_or_no_answer_yet_gets_no_row_and_the_rest_still_load(tmp_path):
    whole = gzip.compress(VTT.encode())
    for name, data in {"a-1": whole[: len(whole) // 2], "a-3": whole}.items():
        path = tmp_path / "raw_gz" / f"{name}.vtt.gz"
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)
    lines = [
        {"identifier": "a-1", "chars": 9, "saved_path": "raw_gz/a-1.vtt.gz"},
        {"identifier": "a-2", "chars": 0, "error": None},
        {"identifier": "a-3", "chars": 9, "saved_path": "raw_gz/a-3.vtt.gz"},
    ]
    (tmp_path / "manifest.jsonl").write_text("\n".join(map(json.dumps, lines)))
    assert [(row[0], row[5]) for row in cap.load_rows(tmp_path)] == [("a-3", "ok")]


def test_a_transcript_we_hold_is_never_blanked():
    assert "WHERE EXCLUDED.status = 'ok' OR" in cap.UPSERT_TRANSCRIPT
    assert "COALESCE(EXCLUDED.segments" in cap.UPSERT_TRANSCRIPT
