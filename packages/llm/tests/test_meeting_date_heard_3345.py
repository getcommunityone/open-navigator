"""#3345: the meeting reads ask for the date heard, and a recheck still finds the reads made before they did."""

import argparse
import json

from llm.claude import meeting_pass2 as p2
from llm.gemini import audio_extract as ae


def test_the_claude_prompt_asks_for_the_date_said_and_not_the_one_on_file():
    text = "".join(b["text"] for b in p2.build_system_blocks(ae.tier1_subquestions()))
    assert '"date_heard": "YYYY-MM-DD"|null' in text and '"date_heard_turn": str|null' in text
    assert 'never\n  from the "Place" and "Meeting date" line' in text
    assert p2.PROMPT_VERSION == "pass2-v5"


def test_the_sides_pass_keeps_its_own_version():
    # pass2-v2 to v4 are the sides pass, so a whole-meeting read is never filed as one
    assert p2.SIDES_PROMPT_VERSION not in p2.READ_VERSIONS


def test_a_recheck_finds_an_older_read_and_keeps_its_version(tmp_path, monkeypatch):
    monkeypatch.setattr(ae, "_cache_dir", lambda vid: tmp_path / vid)
    folder = tmp_path / "v1"
    folder.mkdir()
    transcript = folder / "transcribe-20261210_090000-snapped.txt"
    transcript.write_text("5 | S1 | official | | Call to order.\n")
    reply = folder / "reply.json"
    reply.write_text("{}")
    attempt = {"model": p2.DEFAULT_MODEL, "reply_file": str(reply), "cost_usd": 0.01}
    old = {"video_id": "v1", "transcript": str(transcript), "attempts": [attempt], "cost_usd": 0.01, "passed": False}
    (folder / "pass2-v1-20261210T110000Z-report.json").write_text(json.dumps(old))

    ae.run_recheck(argparse.Namespace(video_id=["v1"]))

    assert len(list(folder.glob("pass2-v1-*-report.json"))) == 2
    assert not list(folder.glob("pass2-v5-*-report.json"))  # nobody paid for a v5 read
