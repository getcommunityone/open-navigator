---
pr: 6015
branch: feat/6014-daily-email-more-lines
title: "feat(coverage): mayor, council, speaker labels, topics, decisions and frames in the daily email (#6014)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: 9369875bab07c9f6420a16ff39f803c6a63ec504
verdict: approve
---

# PR Review: feat(coverage): mayor, council, speaker labels, topics, decisions and frames in the daily email (#6014)

## Summary

Automated review (#648) for PR #6015 on `feat/6014-daily-email-more-lines`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/body_membership.sql`
- `dbt_project/models/marts/coverage_daily.sql`
- `packages/core-lib/src/core_lib/coverage_report.py`
- `packages/core-lib/tests/test_coverage_report_4445.py`
- `tests/db/test_holds_council_seat_6014.py`
- `web_docs/docs/development/coverage-daily-report.md`

## CI Status

See the PR checks on `9369875bab07`.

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
