"""Caption stance_shape fallback for data-center positions (#1500)."""

from __future__ import annotations

from api.routes.data_centers import (
    JobClaimScope,
    PositionStateCount,
    PositionTotals,
    _speaker_sum,
    build_caption_shape_queries,
    merge_caption_speakers_by_state,
)


def test_speaker_sum_treats_null_as_zero() -> None:
    assert _speaker_sum(PositionTotals()) == 0
    assert _speaker_sum(PositionTotals(speakers_for=2, speakers_against=3)) == 5


def test_caption_shape_queries_scope_florida() -> None:
    scope = JobClaimScope(level="state", state_code="FL", state="Florida", city=None)
    totals_sql, params, quotes_sql, quote_params = build_caption_shape_queries(scope, limit=3)
    assert params == ["FL"]
    assert "clear_for" in totals_sql and "clear_against" in totals_sql
    assert "data_center_comment" in totals_sql
    assert "shape_cue_text" in quotes_sql
    assert "caption_shape" in quotes_sql
    assert quote_params[-1] == 3


def test_merge_caption_fills_only_empty_analysis_states() -> None:
    by_state = [
        PositionStateCount(state_code="TX", speakers_for=2, speakers_against=1, meetings=3),
        PositionStateCount(state_code="FL", speakers_for=0, speakers_against=0, meetings=3),
    ]
    caption = [
        {"state_code": "FL", "speakers_for": 2, "speakers_against": 7, "meetings": 5},
        {"state_code": "TX", "speakers_for": 9, "speakers_against": 9, "meetings": 9},
    ]
    merged, source = merge_caption_speakers_by_state(by_state, caption)
    by_code = {r.state_code: r for r in merged}
    assert by_code["TX"].speakers_for == 2  # analysed wins; caption not double-counted
    assert by_code["FL"].speakers_for == 2
    assert by_code["FL"].speakers_against == 7
    assert by_code["FL"].meetings == 5
    assert source == "mixed"
