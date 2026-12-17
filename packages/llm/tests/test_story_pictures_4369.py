"""The story picture maker (#4369): what it asks for, what it spends, and the files it writes. Never calls Gemini."""

from __future__ import annotations

import base64
import io
import re
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from llm.gemini import story_pictures as sp
from PIL import Image

REPO = Path(__file__).resolve().parents[3]


def _jpeg(size: tuple[int, int] = (1376, 768)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, (40, 60, 80)).save(buf, "JPEG")
    return buf.getvalue()


@pytest.fixture
def run(monkeypatch, tmp_path):
    """Run the CLI with one paid key, no budget log and a stand-in for the paid call."""
    asked: list[float] = []
    monkeypatch.setattr(
        sp,
        "available_keys",
        lambda: [SimpleNamespace(name="P", value="x", tier="paid")],
    )
    monkeypatch.setattr(
        sp, "require_budget", lambda **kw: asked.append(kw["estimate_usd"])
    )

    def go(generate, *args: str) -> int:
        monkeypatch.setattr(sp, "generate", generate)
        return sp.main(
            [
                "--out",
                str(tmp_path / "out"),
                "--originals",
                str(tmp_path / "orig"),
                *args,
            ]
        )

    return SimpleNamespace(
        go=go, asked=asked, out=tmp_path / "out", originals=tmp_path / "orig"
    )


def test_every_picture_name_on_the_site_has_a_scene():
    source = (REPO / "web_app/src/utils/storyPictures.ts").read_text(encoding="utf-8")
    block = re.search(r"STORY_PICTURES = \[(.*?)\]", source, re.DOTALL)
    assert block
    assert set(re.findall(r"'([a-z-]+)'", block.group(1))) == set(sp.SCENES)


def test_the_request_asks_for_one_wide_picture_with_no_people_words_or_symbols():
    body = sp.request_body("city-hall")
    assert body["response_format"]["aspect_ratio"] == "16:9"
    for rule in (
        "No people",
        "No readable words",
        "No logos",
        "religious symbols",
        "political symbols",
    ):
        assert rule in body["input"]


def test_the_picture_is_found_wherever_the_reply_puts_it(monkeypatch):
    monkeypatch.setattr(sp, "record_llm_call", lambda **_: None)
    data = base64.b64encode(b"picture").decode()
    reply = {
        "status": "completed",
        "steps": [
            {
                "content": [
                    {"type": "text", "text": "ok"},
                    {"type": "image", "data": data},
                ]
            }
        ],
    }
    key = SimpleNamespace(name="P", value="x", tier="paid")
    assert (
        sp.generate("parks", key, post=lambda *_, **__: httpx.Response(200, json=reply))
        == b"picture"
    )
    with pytest.raises(ValueError, match="no picture"):
        sp.generate(
            "parks",
            key,
            post=lambda *_, **__: httpx.Response(200, json={"status": "completed"}),
        )


def test_both_sizes_are_exactly_sixteen_by_nine(tmp_path):
    sp.write_webp(_jpeg(), "parks", tmp_path)
    assert Image.open(tmp_path / "parks.webp").size == (1344, 756)
    assert Image.open(tmp_path / "parks-400.webp").size == (400, 225)


def test_a_picture_already_bought_is_not_bought_again(run):
    run.originals.mkdir()
    (run.originals / "parks.jpg").write_bytes(_jpeg())

    def never(*_):
        raise AssertionError("bought again")

    assert run.go(never, "--only", "parks") == 0
    assert run.asked == []
    assert (run.out / "parks.webp").exists()


def test_the_run_stops_before_it_passes_the_cap(run):
    bought: list[str] = []

    def buy(name, _key):
        bought.append(name)
        return _jpeg()

    assert run.go(buy, "--only", "parks", "buses", "laws", "--max-usd", "0.2") == 3
    assert len(bought) == 2
    assert run.asked == [0.2]


def test_a_dropped_connection_counts_towards_the_cap(run):
    tries: list[str] = []

    def drop(name, _key):
        tries.append(name)
        raise httpx.RemoteProtocolError("gone")

    assert run.go(drop, "--only", "parks", "--max-usd", "0.2") == 2
    assert len(tries) == 2


def _mean(im: Image.Image) -> float:
    return sum(im.convert("L").getdata()) / (im.width * im.height)


def test_a_dark_picture_is_lifted_and_a_bright_one_left_alone_4384():
    dark = Image.new("RGB", (64, 36), (30, 40, 50))
    bright = Image.new("RGB", (64, 36), (170, 180, 190))
    assert abs(_mean(sp._lift(dark)) - _mean(dark)) > 20
    assert _mean(sp._lift(dark)) <= sp.TARGET_BRIGHTNESS + 1
    assert sp._lift(bright).tobytes() == bright.tobytes()


def test_black_and_white_stay_put_so_lamps_dont_burn_out_4384():
    im = Image.new("RGB", (2, 1))
    im.putpixel((0, 0), (0, 0, 0))
    im.putpixel((1, 0), (255, 255, 255))
    out = sp._lift(im)
    assert out.getpixel((0, 0)) == (0, 0, 0)
    assert out.getpixel((1, 0)) == (255, 255, 255)
