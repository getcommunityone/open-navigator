"""Offline tests for timezone-aware UTC handling in pipeline metrics and DeltaLakePipeline."""
from __future__ import annotations

import warnings
from datetime import datetime, timedelta, timezone
from pathlib import Path

from core_lib.pipeline.metrics import PipelineRun
from ingestion.delta_lake import DeltaLakePipeline


def test_pipeline_run_duration_aware_started_at_no_finished_at():
    started = datetime.now(timezone.utc) - timedelta(seconds=5)
    run = PipelineRun(run_id="r1", source="test", started_at=started)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", DeprecationWarning)
        dur = run.duration
    assert isinstance(dur, timedelta)
    assert dur >= timedelta(seconds=5)
    assert not [w for w in caught if "utcnow" in str(w.message)]


def test_pipeline_run_duration_naive_started_at_no_finished_at():
    started = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=3)
    run = PipelineRun(run_id="r2", source="test", started_at=started)
    dur = run.duration
    assert isinstance(dur, timedelta)
    assert dur >= timedelta(seconds=3)


def test_pipeline_run_duration_mixed_aware_and_naive():
    started = datetime(2026, 5, 1, 12, 0, 0, tzinfo=timezone.utc)
    finished = datetime(2026, 5, 1, 12, 1, 30)
    run = PipelineRun(run_id="r3", source="test", started_at=started, finished_at=finished)
    assert run.duration == timedelta(seconds=90)


def test_pipeline_run_duration_both_aware():
    started = datetime(2026, 5, 1, 12, 0, 0, tzinfo=timezone.utc)
    finished = datetime(2026, 5, 1, 12, 2, 0, tzinfo=timezone.utc)
    run = PipelineRun(run_id="r4", source="test", started_at=started, finished_at=finished)
    assert run.duration == timedelta(minutes=2)


def test_delta_lake_write_advocacy_opportunities_uses_aware_utc():
    pipeline = DeltaLakePipeline()
    opps = [{"opportunity_id": "opp-1"}]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", DeprecationWarning)
        pipeline.write_advocacy_opportunities(opps)

    assert opps[0]["status"] == "active"
    assert opps[0]["_processing_timestamp"].tzinfo is timezone.utc
    assert opps[0]["created_at"].tzinfo is timezone.utc
    assert not [w for w in caught if "utcnow" in str(w.message)]


def test_delta_lake_other_write_methods_emit_no_utcnow_deprecation():
    pipeline = DeltaLakePipeline()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", DeprecationWarning)
        pipeline.write_raw_documents([{"document_id": "d1"}])
        pipeline.write_parsed_documents([{"document_id": "d1"}])
        pipeline.write_classifications(
            [{"document_id": "d1", "municipality": "X", "state": "CA", "meeting_date": "2026-05-01"}]
        )
        pipeline.write_sentiment_analysis(
            [{"document_id": "d1", "municipality": "X", "state": "CA", "meeting_date": "2026-05-01"}]
        )
        pipeline.write_advocacy_materials(
            [
                {
                    "opportunity_id": "opp-1",
                    "municipality": "X",
                    "state": "CA",
                    "topic": "water",
                    "generated_at": "2026-05-01",
                    "materials": {
                        "email": {"subject": "Hi", "body": "Body"},
                        "talking_points": [],
                        "social_media": {},
                        "policy_brief": {},
                    },
                }
            ]
        )
    assert not [w for w in caught if "utcnow" in str(w.message)]


def test_no_utcnow_in_target_files():
    root = Path(__file__).resolve().parents[1]
    for rel in (
        "packages/core-lib/src/core_lib/pipeline/metrics.py",
        "packages/ingestion/src/ingestion/delta_lake.py",
    ):
        text = (root / rel).read_text(encoding="utf-8")
        assert "utcnow" not in text
