"""The free-key pass's meeting list from the side-or-vote scores (#3973): pure parts, no database."""

from __future__ import annotations

from llm.gemini import free_daily as fd
from llm.gemini import free_daily_list as fl


def _score(vid, slug, score, public=0, hits=1, year="2026"):
    return {
        "video_id": vid,
        "topic_slug": slug,
        "score": score,
        "public_markers": public,
        "topic_hits": hits,
        "year": year,
    }


def test_best_by_meeting_keeps_unread_2026_youtube_and_flags():
    rows = [
        _score("a", "housing", 1.0, public=2),
        _score("a", "data-centers", 0.5, public=0),
        _score("b", "housing", 2.0),
        _score("done", "housing", 3.0),
        _score("old", "housing", 3.0, year="2025"),
        _score("openpublica:x", "housing", 3.0),
        _score("c", "data-centers", 0.1, hits=0),
    ]
    best = fl.best_by_meeting(rows, done={"done"})
    assert set(best) == {"a", "b", "c"}
    assert best["a"] == {"score": 0.5, "public_comment": False, "data_center": True}
    assert best["b"]["data_center"] is False and best["b"]["public_comment"] is False
    assert best["c"]["data_center"] is False  # no phrase hit on the topic


def test_build_rows_drops_unplaced_short_and_other_years():
    best = {
        v: {"score": 1.0, "public_comment": False, "data_center": False} for v in "abcd"
    }
    meetings = [
        {
            "video_id": "a",
            "place": "Athens",
            "state": "AL",
            "date": "2026-04-27",
            "minutes": 92,
            "title": "Council",
        },
        {
            "video_id": "b",
            "place": None,
            "state": "AL",
            "date": "2026-04-27",
            "minutes": 92,
            "title": "",
        },
        {
            "video_id": "c",
            "place": "X",
            "state": "AL",
            "date": "2026-04-27",
            "minutes": 5,
            "title": "",
        },
        {
            "video_id": "d",
            "place": "X",
            "state": "AL",
            "date": "2025-12-31",
            "minutes": 60,
            "title": "",
        },
    ]
    rows = fl.build_rows(best, meetings)
    assert [r["video_id"] for r in rows] == ["a"]
    assert rows[0]["minutes"] == 92 and rows[0]["date"] == "2026-04-27"


def test_rows_sort_data_center_then_public_comment_then_score():
    best = {
        "low_dc": {"score": 0.1, "public_comment": False, "data_center": True},
        "dc_pub": {"score": 0.2, "public_comment": True, "data_center": True},
        "top": {"score": 9.0, "public_comment": True, "data_center": False},
    }
    meetings = [
        {
            "video_id": v,
            "place": "P",
            "state": "AL",
            "date": "2026-01-01",
            "minutes": 60,
            "title": "",
        }
        for v in best
    ]
    order = [m["video_id"] for m in fd.order_meetings(fl.build_rows(best, meetings))]
    assert order == ["dc_pub", "low_dc", "top"]


def test_data_center_tier_uses_the_data_center_topic_not_another():
    rows = [
        _score("m", "zoning", 3.0, public=5),
        _score("m", "data-centers", 0.4, public=0),
        _score("n", "data-centers", 0.2, public=1),
        _score("n", "housing", 9.0, public=0),
    ]
    best = fl.best_by_meeting(rows, done=set())
    assert best["m"] == {"score": 0.4, "public_comment": False, "data_center": True}
    assert best["n"] == {"score": 0.2, "public_comment": True, "data_center": True}


def test_refuses_a_non_local_database(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_SKIP_DOTENV", "1")
    scores = tmp_path / "s.jsonl"
    scores.write_text("{}\n")
    out = tmp_path / "meetings.json"
    rc = fl.main(
        [
            "--scores",
            str(scores),
            "--out",
            str(out),
            "--database-url",
            "postgresql://u:p@ep-x.neon.tech/db",
        ]
    )
    assert rc == 1 and not out.exists()
