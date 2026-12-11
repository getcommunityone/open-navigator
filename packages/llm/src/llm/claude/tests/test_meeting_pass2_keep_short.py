"""#3266: a sides read short only on recall is kept when it gives more residents a side than the read it replaces."""

from __future__ import annotations

import json

from llm.claude import meeting_pass2 as mp

RECALL = "sides recall 74% is under 80%: 32 of 43 residents who mentioned a topic got a side"


def _side(label: str, side: str = "against", role: str = "public") -> dict:
    return {"speaker_label": label, "side": side, "role": role, "proposition_slug": "data-centers.p2-siting"}


def _report(sides: list[dict], problems: list[str], passed: bool = False) -> dict:
    return {"passed": passed, "problems": problems, "sides_kept": sides}


def test_counts_only_residents_who_took_a_side():
    r = _report([_side("S1"), _side("S1", "for"), _side("S2", "no_side"), _side("S3", role="official")], [])
    assert mp.residents_with_side(r) == 1


def test_kept_when_more_residents_than_the_old_read():
    new = _report([_side("S1"), _side("S2"), _side("S3")], [RECALL])
    out = mp.keep_short_recall(new, _report([_side("S1")], [], passed=True))
    assert out["passed"] is True and out["problems"] == [] and out["recall_short"] is True
    assert "3 residents a side against 1" in out["notes"][-1]


def test_not_kept_when_no_gain():
    new = _report([_side("S1")], [RECALL])
    out = mp.keep_short_recall(new, _report([_side("S1"), _side("S2")], [], passed=True))
    assert out["passed"] is False and out["problems"] == [RECALL]


def test_not_kept_with_any_other_problem():
    new = _report([_side("S1"), _side("S2")], [RECALL, "windows [2] of 3 were not read"])
    out = mp.keep_short_recall(new, _report([], [], passed=True))
    assert out["passed"] is False


def test_keep_short_cli_rewrites_report(tmp_path):
    d = tmp_path / "vid1"
    d.mkdir()
    (d / "pass2-v1-20261210T000000Z-report.json").write_text(json.dumps(_report([_side("S1")], [], passed=True)))
    new = _report([_side("S1"), _side("S2")], [RECALL])
    new["sides_from"] = "/elsewhere/pass2-v1-20261210T000000Z-report.json"
    path = d / f"{mp.SIDES_PROMPT_VERSION}-20261211T000000Z-report.json"
    path.write_text(json.dumps(new))

    class NS:
        video_id = "vid1"

    assert mp.run_keep_short(NS(), audio_root=tmp_path) == 0
    assert json.loads(path.read_text())["passed"] is True
