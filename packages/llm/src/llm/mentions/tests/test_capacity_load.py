"""Tests for llm.mentions.capacity_load (#3390): capacity.json -> bronze rows. Files are written for the tests."""

from __future__ import annotations

import json
from pathlib import Path

from llm.mentions import capacity_load
from llm.mentions.capacity_load import KEY, UPSERT, collect, org_key, rows_from_file


def _doc(capacities: list[dict]) -> dict:
    return {
        "video_id": "vid_test_01",
        "transcript_id": "pass1_v3",
        "version": "capacity-v1",
        "extracted_at": "2026-12-15T10:00:00+00:00",
        "turn_count": 40,
        "capacities": capacities,
    }


def _cap(
    speaker: str, cap: str, turn: str, org: str | None = None, rule: str = "self:test"
) -> dict:
    return {
        "speaker_label": speaker,
        "speaker_capacity": cap,
        "speaker_org_name": org,
        "evidence_turn_id": turn,
        "start_seconds": 120,
        "rule": rule,
    }


def _write(folder: Path, doc: dict) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / "capacity.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    return p


def test_rows_carry_the_meeting_and_the_evidence(tmp_path: Path) -> None:
    p = _write(
        tmp_path / "vid_test_01",
        _doc(
            [
                _cap("Speaker 3", "business_owner", "t12"),
                _cap("Speaker 3", "resident", "t12"),
                _cap("Speaker 5", "advocacy_group", "t20", org="Test  Valley Alliance"),
            ]
        ),
    )
    rows = rows_from_file(p)
    assert len(rows) == 3
    group = next(r for r in rows if r["speaker_capacity"] == "advocacy_group")
    assert group["speaker_org_name"] == "Test  Valley Alliance"
    assert group["org_key"] == "test valley alliance"
    assert all(
        r["video_id"] == "vid_test_01" and r["transcript_id"] == "pass1_v3"
        for r in rows
    )
    assert all(r["version"] == "capacity-v1" for r in rows)
    resident = next(r for r in rows if r["speaker_capacity"] == "resident")
    assert resident["org_key"] == "" and resident["speaker_org_name"] is None
    assert resident["evidence_turn_id"] == "t12" and resident["start_seconds"] == 120


def test_unknown_capacity_or_missing_speaker_is_skipped(tmp_path: Path) -> None:
    p = _write(
        tmp_path / "vid_test_01",
        _doc(
            [
                _cap("Speaker 1", "made_up", "t1"),
                _cap("", "resident", "t2"),
                _cap("Speaker 2", "parent", "t3"),
            ]
        ),
    )
    assert [r["speaker_capacity"] for r in rows_from_file(p)] == ["parent"]


def test_a_repeated_key_keeps_the_first_turn(tmp_path: Path) -> None:
    p = _write(
        tmp_path / "vid_test_01",
        _doc(
            [
                _cap("Speaker 5", "advocacy_group", "t20", org="Test Alliance"),
                _cap("Speaker 5", "advocacy_group", "t31", org="test alliance"),
            ]
        ),
    )
    (row,) = rows_from_file(p)
    assert row["evidence_turn_id"] == "t20"


def test_collect_reads_every_folder_and_skips_a_broken_file(tmp_path: Path) -> None:
    _write(tmp_path / "a", _doc([_cap("Speaker 1", "veteran", "t1")]))
    _write(tmp_path / "b", _doc([_cap("Speaker 2", "neighbor", "t4")]))
    (tmp_path / "c").mkdir()
    (tmp_path / "c" / "capacity.json").write_text("{not json", encoding="utf-8")
    rows = collect(tmp_path)
    assert sorted(r["speaker_capacity"] for r in rows) == ["neighbor", "veteran"]


def test_no_verbatim_text_column() -> None:
    assert "text" not in capacity_load.COLS and "quote" not in " ".join(
        capacity_load.COLS
    )


def test_upsert_conflicts_on_the_key() -> None:
    assert f"ON CONFLICT ({', '.join(KEY)})" in UPSERT
    assert "org_key" in KEY and org_key(None) == ""


def test_dry_run_writes_nothing(tmp_path: Path, monkeypatch) -> None:
    _write(tmp_path / "a", _doc([_cap("Speaker 1", "veteran", "t1")]))

    def boom(*a, **k):  # pragma: no cover - must not be called
        raise AssertionError("dry run must not write")

    monkeypatch.setattr(capacity_load, "write", boom)
    assert capacity_load.main(["--dir", str(tmp_path), "--dry-run"]) == 0
