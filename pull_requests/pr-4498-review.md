---
pr: 4498
branch: fix/2559-mentions-per-meeting-api
title: "feat(api): mentions per meeting by year in topic_meeting_year, timeline and yoy (#2559)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: e4582ef73b50d11256ae20fa288942318378a880
verdict: approve
---

# PR Review: feat(api): mentions per meeting by year in topic_meeting_year, timeline and yoy (#2559)

## Summary

Automated review (#648) for PR #4498 on `fix/2559-mentions-per-meeting-api`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_timeline.py`
- `api/routes/topic_yoy.py`
- `dbt_project/contracts/topic_meeting_year.odcs.yaml`
- `dbt_project/models/marts/_schema_topic_meeting_year.yml`
- `dbt_project/models/marts/topic_meeting_year.sql`
- `tests/test_api_topic_timeline.py`
- `tests/test_api_topic_yoy.py`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/trend-measures.md`

## CI Status

See the PR checks on `e4582ef73b50`.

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
