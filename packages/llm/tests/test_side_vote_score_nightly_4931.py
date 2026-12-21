from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from llm.claude import side_vote_score_nightly as mod


def test_load_scored_pairs_reads_existing_jsonl(tmp_path: Path) -> None:
    f = tmp_path / "al.jsonl"
    f.write_text(
        "\n".join(
            [
                json.dumps(
                    {"video_id": "v1", "topic_slug": "data-centers", "score": 0.9}
                ),
                "",
                json.dumps({"video_id": "v2", "topic_slug": "housing", "score": 0.4}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    assert mod.load_scored_pairs([f]) == {
        ("v1", "data-centers"),
        ("v2", "housing"),
    }


def test_filter_unscored_drops_seen_pairs_and_unused_meetings() -> None:
    cands = {
        "pairs": {
            ("v1", "data-centers"): 2026,
            ("v2", "data-centers"): 2026,
        },
        "meetings": {
            "v1": ("jid-1", "2026-12-10"),
            "v2": ("jid-2", "2026-12-18"),
        },
    }
    pairs, meetings = mod.filter_unscored(cands, {("v1", "data-centers")})
    assert pairs == {("v2", "data-centers"): 2026}
    assert meetings == {"v2": ("jid-2", "2026-12-18")}


def test_score_new_meetings_skips_scored_and_sorts_desc() -> None:
    def fake_load_candidates(state, years, database_url=None):
        return {
            "pairs": {
                ("v_old", "data-centers"): 2026,
                ("v_new_low", "housing"): 2026,
                ("v_new_high", "data-centers"): 2026,
            },
            "meetings": {
                "v_old": ("j1", "2026-12-01"),
                "v_new_low": ("j2", "2026-12-18"),
                "v_new_high": ("j3", "2026-12-19"),
            },
        }

    def fake_score_pairs(texts, pairs, phrases, agenda, weights):
        return [
            {
                "video_id": vid,
                "topic_slug": slug,
                "score": 0.8 if vid == "v_new_high" else 0.2,
            }
            for vid, slug in pairs
        ]

    with (
        patch.object(mod.svs, "load_phrases", return_value={}),
        patch.object(mod.svs, "load_candidates", side_effect=fake_load_candidates),
        patch.object(mod.svs, "load_texts", return_value={}),
        patch.object(mod.svs, "load_agenda_hits", return_value={}),
        patch.object(mod.svs, "score_pairs", side_effect=fake_score_pairs),
    ):
        rows = mod.score_new_meetings(
            year=2026,
            states=["AL"],
            already_scored={("v_old", "data-centers")},
            weights={},
        )

    assert [r["video_id"] for r in rows] == ["v_new_high", "v_new_low"]
    assert all(r["year"] == "2026" and r["state_code"] == "AL" for r in rows)


def test_main_writes_dated_jsonl_and_skips_when_empty(tmp_path: Path) -> None:
    out_dir = tmp_path / "scores"
    fake_rows = [
        {"video_id": "v2", "topic_slug": "data-centers", "score": 0.75, "year": "2026"}
    ]
    with (
        patch.object(mod, "load_states_with_candidates", return_value=["AL"]),
        patch.object(mod, "score_new_meetings", return_value=fake_rows),
    ):
        rc = mod.main(
            [
                "--year",
                "2026",
                "--existing",
                str(tmp_path / "none*.jsonl"),
                "--out-dir",
                str(out_dir),
                "--date",
                "2026-12-21",
            ]
        )
    assert rc == 0
    written = out_dir / "2026-12-21.jsonl"
    assert written.exists()
    assert json.loads(written.read_text(encoding="utf-8").strip()) == fake_rows[0]

    with (
        patch.object(mod, "load_states_with_candidates", return_value=["AL"]),
        patch.object(mod, "score_new_meetings", return_value=[]),
    ):
        rc2 = mod.main(
            [
                "--year",
                "2026",
                "--existing",
                str(written),
                "--out-dir",
                str(out_dir),
                "--date",
                "2026-12-22",
            ]
        )
    assert rc2 == 0
    assert not (out_dir / "2026-12-22.jsonl").exists()
