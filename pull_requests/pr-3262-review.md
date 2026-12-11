---
pr: 3262
branch: fix/3218-one-meeting-key
title: "fix(dbt): one government meeting on YouTube and OpenPublica is counted once (#3218)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 5d7b70eeced69c6905f501ba58ea358ca40d50e3
verdict: approve
---

# PR Review: fix(dbt): one government meeting on YouTube and OpenPublica is counted once (#3218)

## Summary

Automated review (#648) for PR #3262 on `fix/3218-one-meeting-key`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/meetings.py`
- `api/routes/openpublica_meetings.py`
- `dbt_project/contracts/meeting_source_map.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/recorded_meeting_year.odcs.yaml`
- `dbt_project/contracts/topic_meeting_year.odcs.yaml`
- `dbt_project/macros/date_in_title.sql`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/intermediate/_schema_int_meeting_copy.yml`
- `dbt_project/models/intermediate/int_meeting_copy__overlap.sql`
- `dbt_project/models/marts/_schema_meeting_source_map.yml`
- `dbt_project/models/marts/_schema_recorded_meeting_year.yml`
- `dbt_project/models/marts/_schema_topic_meeting_year.yml`
- `dbt_project/models/marts/meeting_source_map.sql`
- `dbt_project/models/marts/recorded_meeting_year.sql`
- `dbt_project/models/marts/topic_meeting_year.sql`
- `dbt_project/models/staging/_schema_stg_openpublica.yml`
- `dbt_project/models/staging/stg_openpublica__meetings.sql`
- `packages/llm/src/llm/claude/side_vote_score.py`
- `packages/llm/src/llm/claude/tests/test_side_vote_score.py`
- `tests/test_api_meeting_summary.py`
- `tests/test_api_openpublica_meetings.py`
- `web_app/src/components/MeetingSummarySection.test.tsx`
- `web_app/src/components/MeetingSummarySection.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/MeetingByVideo.test.tsx`
- `web_app/src/pages/MeetingByVideo.tsx`
- `web_app/src/pages/MeetingDetail.tsx`
- `web_app/src/pages/OpenPublicaMeeting.tsx`
- `web_docs/docs/development/trend-measures.md`

## CI Status

See the PR checks on `5d7b70eeced6`.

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
