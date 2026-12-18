"""The transcript job leaves out videos of gated channels (#3788).

A Spanish-language personal channel stored under Alicia, Arkansas cost the caption run 9 minutes on 2026-12-15.
The served meetings already drop channels the classifier flags (``int_youtube_gated_channel``, #1771); the
transcript job now applies the same rule when it picks a place's videos (#3803).

Until a reviewer writes a ``manual_seed`` verdict for Alicia's / Benson's wrong channels, the gate does
not skip them (unscored channels stay fetchable). Fixture channel ids and owner SQL live in
``fixtures/youtube_wrong_channels_3788.py`` and ``youtube-junk-channel-gate.md``.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any, Self

import pytest
from scrapers.youtube import backfill_jurisdiction_transcripts as bf

# Fixture module (not a package): load by path like other scrapers test fixtures.
_FIX = Path(__file__).parent / "fixtures" / "youtube_wrong_channels_3788.py"
_spec = importlib.util.spec_from_file_location("youtube_wrong_channels_3788", _FIX)
assert _spec and _spec.loader
_fix = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_fix)
ALICIA_AR_WRONG_CHANNEL = _fix.ALICIA_AR_WRONG_CHANNEL
BENSON_AZ_WRONG_CHANNEL = _fix.BENSON_AZ_WRONG_CHANNEL
WRONG_CHANNELS_3788 = _fix.WRONG_CHANNELS_3788


class _Cur:
    def __init__(self, sink: dict[str, Any], rows: list[dict[str, Any]]) -> None:
        self.sink = sink
        self.rows = rows

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *a: object) -> None:
        return None

    def execute(self, sql: str, params: Any = None) -> None:
        self.sink["sql"] = sql
        self.sink["params"] = params

    def fetchall(self) -> list[dict[str, Any]]:
        return list(self.rows)


class _Conn:
    def __init__(self, sink: dict[str, Any], rows: list[dict[str, Any]]) -> None:
        self.sink = sink
        self.rows = rows

    def cursor(self, **_k: Any) -> _Cur:
        return _Cur(self.sink, self.rows)

    def close(self) -> None:
        return None


def _capture(monkeypatch: pytest.MonkeyPatch, rows: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    import psycopg2

    sink: dict[str, Any] = {}
    monkeypatch.setattr(psycopg2, "connect", lambda *_a, **_k: _Conn(sink, rows or []))
    return sink


def _pending_row(*, video_id: str, channel_id: str, jurisdiction_id: str, title: str) -> dict[str, Any]:
    return {
        "video_id": video_id,
        "video_url": f"https://www.youtube.com/watch?v={video_id}",
        "title": title,
        "event_id": None,
        "event_date": None,
        "jurisdiction_id": jurisdiction_id,
        "channel_id": channel_id,
        "duration_minutes": None,
        "published_at": None,
        "last_updated": None,
        "audio_file_path": None,
        "transcript_download_attempts": 0,
        "transcript_download_at": None,
        "transcript_file_error": None,
        "bronze_has_transcript": False,
    }


def test_gate_is_on_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    sink = _capture(monkeypatch)
    bf.fetch_pending_videos("dsn", "alicia_0500700", limit=10, skip_bronze=False)
    sql = sink["sql"]
    assert "bronze.bronze_youtube_channel_classification" in sql
    assert "gc.is_junk IS TRUE OR gc.is_government IS FALSE" in sql
    assert "NOT EXISTS" in sql
    # The gate filters before the per-place cap, so N stays N good videos.
    assert sql.index("bronze_youtube_channel_classification") < sql.index("LIMIT")
    # No extra placeholders: params are unchanged.
    assert sink["params"] == ["alicia_0500700", 10]


def test_gate_does_not_drop_unscored_channels() -> None:
    # A channel with no verdict (or both flags null) is not gated: only positive flags count.
    clause = bf.GATED_CHANNEL_CLAUSE
    assert "IS TRUE" in clause and "IS FALSE" in clause
    assert "IS NULL" not in clause and "IS NOT TRUE" not in clause


def test_gate_can_be_turned_off(monkeypatch: pytest.MonkeyPatch) -> None:
    sink = _capture(monkeypatch)
    bf.fetch_pending_videos("dsn", "alicia_0500700", limit=10, skip_bronze=False, exclude_gated_channels=False)
    assert "bronze_youtube_channel_classification" not in sink["sql"]


def test_gate_composes_with_days_and_video_filters(monkeypatch: pytest.MonkeyPatch) -> None:
    sink = _capture(monkeypatch)
    bf.fetch_pending_videos("dsn", "benson_0405770", limit=5, skip_bronze=True, days=14, video_id="VxKMJD51Ub0")
    assert sink["params"] == ["benson_0405770", "VxKMJD51Ub0", 14, 5]
    assert "bronze_youtube_channel_classification" in sink["sql"]


def test_gate_clause_matches_dbt_junk_channel_rule() -> None:
    """Same positive flags as ``int_youtube_gated_channel`` / the served-meeting gate."""
    dbt = Path("dbt_project/models/intermediate/int_youtube_gated_channel.sql").read_text(encoding="utf-8")
    assert "is_junk is true or is_government is false" in dbt.lower()
    clause = bf.GATED_CHANNEL_CLAUSE.lower()
    assert "is_junk is true" in clause
    assert "is_government is false" in clause


def test_alicia_fixture_channel_ids_are_stable() -> None:
    assert ALICIA_AR_WRONG_CHANNEL["channel_id"].startswith("UC")
    assert BENSON_AZ_WRONG_CHANNEL["channel_id"].startswith("UC")
    assert ALICIA_AR_WRONG_CHANNEL["jurisdiction_id"] == "alicia_0500700"
    assert BENSON_AZ_WRONG_CHANNEL["jurisdiction_id"] == "benson_0405770"
    assert "NWmLT56ccrk" in ALICIA_AR_WRONG_CHANNEL["sample_video_ids"]
    assert "VxKMJD51Ub0" in BENSON_AZ_WRONG_CHANNEL["sample_video_ids"]
    for case in WRONG_CHANNELS_3788:
        assert case["channel_id"]
        assert case["handle"].startswith("@")


def test_place_with_only_gated_channel_gets_no_caption_fetches(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """After a ``manual_seed`` verdict, the warehouse returns no pending rows for Alicia."""
    sink = _capture(monkeypatch, rows=[])
    rows = bf.fetch_pending_videos(
        "dsn",
        ALICIA_AR_WRONG_CHANNEL["jurisdiction_id"],
        limit=10,
        skip_bronze=False,
    )
    assert rows == []
    assert "bronze_youtube_channel_classification" in sink["sql"]


def test_unscored_alicia_videos_still_fetched_until_verdict(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No classification row yet: the gate keeps the place's videos (as #3803 documented)."""
    case = ALICIA_AR_WRONG_CHANNEL
    pending = [
        _pending_row(
            video_id=vid,
            channel_id=case["channel_id"],
            jurisdiction_id=case["jurisdiction_id"],
            title=title,
        )
        for vid, title in zip(case["sample_video_ids"], case["sample_titles"], strict=True)
    ]
    _capture(monkeypatch, rows=pending)
    rows = bf.fetch_pending_videos("dsn", case["jurisdiction_id"], limit=10, skip_bronze=False)
    assert [r["video_id"] for r in rows] == case["sample_video_ids"]
    assert all(r["channel_id"] == case["channel_id"] for r in rows)


def test_owner_doc_lists_alicia_and_benson_channel_ids() -> None:
    doc = Path("web_docs/docs/development/youtube-junk-channel-gate.md").read_text(encoding="utf-8")
    assert ALICIA_AR_WRONG_CHANNEL["channel_id"] in doc
    assert BENSON_AZ_WRONG_CHANNEL["channel_id"] in doc
    assert "manual_seed" in doc
    assert "Do not delete" in doc or "never delete" in doc.lower() or "Nothing is deleted from bronze" in doc
