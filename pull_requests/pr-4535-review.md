---
pr: 4535
branch: feat/4468-coverage-metro-view
title: "feat(coverage): a metro view in the daily coverage report (#4468)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: e708bddbdacb220f34d341e4167a8a13e7b41bd4
verdict: approve
---

# PR Review: feat(coverage): a metro view in the daily coverage report (#4468)

## Summary

Automated review (#648) for PR #4535 on `feat/4468-coverage-metro-view`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_coverage_daily.yml`
- `dbt_project/models/marts/_schema_coverage_metro.yml`
- `dbt_project/models/marts/coverage_daily.sql`
- `dbt_project/models/marts/coverage_metro.sql`
- `packages/core-lib/src/core_lib/coverage_report.py`
- `packages/core-lib/tests/test_coverage_report_metro_4468.py`
- `web_docs/docs/development/coverage-daily-report.md`

## CI Status

See the PR checks on `e708bddbdacb`.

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
