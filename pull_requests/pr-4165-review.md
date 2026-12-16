---
pr: 4165
branch: feat/1292-overview-meetings-drill
title: "feat(stories): open the Overview's meetings count as a list of its meetings"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: eae831ebb22c2add521216f68e6ecedfc3c22251
verdict: approve
---

# PR Review: feat(stories): open the Overview's meetings count as a list of its meetings

## Summary

Automated review (#648) for PR #4165 on `feat/1292-overview-meetings-drill`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/topic_counted_meetings.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/topic_meeting.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_topic_meeting.yml`
- `dbt_project/models/marts/topic_meeting.sql`
- `dbt_project/models/marts/topic_meeting_year.sql`
- `dbt_project/tests/assert_topic_meeting_adds_up_to_topic_meeting_year.sql`
- `tests/db/test_student_event_exclusions_2030.py`
- `tests/test_api_topic_counted_meetings_1292.py`
- `web_app/src/api/storyDrill.ts`
- `web_app/src/components/stance/KpiDrill.tsx`
- `web_app/src/components/stance/StatRow.test.tsx`
- `web_app/src/components/stance/StatRow.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/utils/dataStory.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `eae831ebb22c`.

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
