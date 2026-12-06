---
pr: 1964
branch: fix/1962-dbt-double-stem-tsquery
title: "fix(dbt): stop double-stemming tsquery in topic_upcoming, int_meeting_cause, and int_meeting_topic_civicsearch"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 0d5ec1317ebda606e06d0979a5f1048174189358
verdict: approve
---

# PR Review: fix(dbt): stop double-stemming tsquery in topic_upcoming, int_meeting_cause, and int_meeting_topic_civicsearch

## Summary

Automated review (#648) for PR #1964 on `fix/1962-dbt-double-stem-tsquery`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/int_meeting_cause.sql`
- `dbt_project/models/intermediate/int_meeting_topic_civicsearch.sql`
- `dbt_project/models/marts/topic_upcoming.sql`
- `tests/db/test_no_double_stem_tsquery_1962.py`

## CI Status

See the PR checks on `0d5ec1317ebd`.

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
