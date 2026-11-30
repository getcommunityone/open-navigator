---
pr: 1610
branch: fix/1609-pipeline-utc-datetime
title: "fix(pipeline): use timezone-aware UTC datetimes in metrics and delta_lake"
author: BlueHopper6
reviewed_at: 2026-11-30
reviewer: github-actions
head_sha: 7e5f1274b507e90c37e6fc0c3ffa150c32de8662
verdict: approve
---

# PR Review: fix(pipeline): use timezone-aware UTC datetimes in metrics and delta_lake

## Summary

Automated review (#648) for PR #1610 on `fix/1609-pipeline-utc-datetime`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/core-lib/src/core_lib/pipeline/metrics.py`
- `packages/ingestion/src/ingestion/delta_lake.py`
- `tests/test_pipeline_utc_datetime.py`

## CI Status

See the PR checks on `7e5f1274b507`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
