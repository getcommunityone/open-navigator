---
pr: 4498
branch: fix/2559-mentions-per-meeting-api
title: "feat(api): mentions per meeting by year in topic_meeting_year, timeline and yoy (#2559)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 32b04341a32a50b63a2190aee22734a076807f67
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
- `pull_requests/pr-4498-review.md`
- `tests/db/test_student_event_exclusions_2030.py`
- `tests/test_api_topic_timeline.py`
- `tests/test_api_topic_yoy.py`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/trend-measures.md`

## CI Status

See the PR checks on `32b04341a32a`.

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
