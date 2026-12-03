---
pr: 1610
branch: fix/1609-pipeline-utc-datetime
title: "fix(pipeline): use timezone-aware UTC datetimes in metrics and delta_lake"
author: BlueHopper6
reviewed_at: 2026-12-02
reviewer: claude (agent /pr-review, supersedes the automated #648 pass)
verdict: approve
---

# PR Review: fix(pipeline): use timezone-aware UTC datetimes in metrics and delta_lake

## Summary

Closes #1609. `core_lib.pipeline.metrics.PipelineRun.duration` stops using the deprecated `datetime.utcnow()` and now subtracts naive and aware timestamps safely. Naive starts keep the old naive-UTC behaviour. `ingestion.delta_lake` stamps `datetime.now(timezone.utc)` in 7 places. New tests are in `tests/test_pipeline_utc_datetime.py`.

## Scope of Change

- `packages/core-lib/src/core_lib/pipeline/metrics.py` (shared library)
- `packages/ingestion/src/ingestion/delta_lake.py`
- `tests/test_pipeline_utc_datetime.py`

## CI Status

Required checks green.

## Testing (shared-library rule, CLAUDE.md)

The tests ran against the branch code in an isolated checkout, with every DB target pointed at an unreachable address:
- `tests/test_pipeline_utc_datetime.py` and all of `packages/core-lib/tests`: **63 passed**.
- Dependents (`packages/ingestion/tests -k pipeline`, `tests/test_core_lib_pipeline.py`): 487 passed. 27 failed, and the **identical 27 fail on `main`** in the same sandbox, from local-env gaps such as missing `pyarrow` (CI has them). **No regressions.**

## Scans

No secrets, fabricated data, personal data or destructive changes.

## Findings

### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nit
- `delta_lake` timestamps are now tz-aware `datetime` objects in pandas columns (`datetime64[ns, UTC]`). That is fine for the stubbed Delta writes today; a real Spark write should keep the column type consistent.

## Verdict

**approve**
