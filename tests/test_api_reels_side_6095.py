"""One full statement for each side of a decision in GET /api/reels (#6095). The DB layer is mocked."""

from __future__ import annotations

import csv
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any

import pytest
import yaml

from api import reel_search
from api.content_safety import is_unsafe, is_unsafe_speech
from api.routes.reels import _queries
from tests.test_api_reels_5432 import _Conn, _get, _no_officials_load, _row  # noqa: F401

ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "packages/ingestion/src/ingestion/meetings/reel_plans/sides"


def _side(reel_id: str = "side-testville-against", **over: Any) -> dict[str, Any]:
    return _row(reel_id, **{
        "kind": "side", "event_decision_id": None, "event_meeting_id": None, "video_id": "openpublica:abc", "player": "file",
        "media_url": "https://archive.org/download/a/a.mp4", "clip_start_seconds": 10, "window_start_seconds": 10, "clip_end_seconds": 90,
        "outcome": "Test result", "vote_yes": 4, "vote_no": 5, "topic_mentions": None, "matched_phrases": None,
        "pair_id": "testville-cameras", "side": "against", "side_label": "Against the cameras", "decided_date": "2026-07-06", **over,
    })  # fmt: skip


def test_a_side_says_its_side_the_result_the_vote_and_the_date(monkeypatch) -> None:
    monkeypatch.setattr(reel_search, "_served", {"officials": None, "clips": {}})
    conn = _Conn([_side()], total=1)
    body = _get(monkeypatch, conn, kinds="side", pair="testville-cameras").json()
    item = body["items"][0]
    assert body["kinds"] == ["side"]
    assert {k: item[k] for k in ("pair_id", "side", "side_label", "decided_date", "outcome", "vote_yes", "vote_no")} == {
        "pair_id": "testville-cameras", "side": "against", "side_label": "Against the cameras", "decided_date": "2026-07-06",
        "outcome": "Test result", "vote_yes": 4, "vote_no": 5,
    }  # fmt: skip
    assert item["event_decision_id"] is None


def test_the_pair_is_bound_and_leaves_only_sides() -> None:
    _count, items, params = _queries(None, None, kinds=("side",), pair="testville-cameras")
    assert "c.kind = 'side'" in items and "testville-cameras" not in items
    assert params == ["testville-cameras", ["side"]]


def test_a_pair_that_is_not_an_id_is_422(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn([], total=0), kinds="side", pair="No such; pair").status_code == 422


def test_every_other_kind_has_no_side(monkeypatch) -> None:
    item = _get(monkeypatch, _Conn([_row("d1")], total=1)).json()["items"][0]
    assert [item[k] for k in ("pair_id", "side", "side_label", "decided_date")] == [None] * 4


def _pairs() -> dict[str, dict[str, dict[str, str]]]:
    with (ROOT / "dbt_project/seeds/curated_side_reel_seed.csv").open(encoding="utf-8", newline="") as f:
        pairs: dict[str, dict[str, dict[str, str]]] = defaultdict(dict)
        for r in csv.DictReader(f):
            assert r["side"] not in pairs[r["pair_id"]], r["reel_id"]
            pairs[r["pair_id"]][r["side"]] = r
    return pairs


@pytest.mark.parametrize("pair_id", sorted(_pairs()))
def test_a_pair_has_both_sides_as_their_reel_plan_has_them(pair_id: str) -> None:
    plan = yaml.safe_load((PLANS / f"{pair_id}.yaml").read_text(encoding="utf-8"))
    sides = _pairs()[pair_id]
    assert set(sides) == {"for", "against"}
    for side, r in sides.items():
        full = plan["full"][side]
        assert r["reel_id"] == f"side-{pair_id}-{side}"
        assert (float(r["start_seconds"]), float(r["end_seconds"])) == (full["start"], full["end"])
        assert (r["side_label"], r["media_url"]) == (full["label"], full["source"])
        # The result on the page is the one in the video: "Cameras stay off, 4–5".
        vote = f", {r['vote_yes']}–{r['vote_no']}" if r["vote_yes"] else ""
        assert r["outcome"] + vote == plan["decision"]["outcome"]
        assert r["meeting_date"] == str(plan["date"])
        assert (date.fromisoformat(r["decided_date"]) if r["decided_date"] else None) == plan["decision"].get("date")
        assert 15 <= full["end"] - full["start"] <= 120
        assert r["speaker_adult_verified"] == r["safety_approved"] == "true"
        assert not is_unsafe(r["headline"], r["body_name"]) and not is_unsafe_speech(r["headline"])
    # Both sides carry the same result, so neither card says more than the other.
    same = ("outcome", "vote_yes", "vote_no", "decided_date", "body_name", "meeting_date", "jurisdiction_id", "topic_slug")
    assert len({tuple(r[k] for k in same) for r in sides.values()}) == 1
