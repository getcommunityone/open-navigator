---
pr: 3798
branch: fix/3716-topic-place-meeting-same-meetings
title: "fix(dbt): topic_place_meeting reads the same meetings as topic_meeting_year"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 065c9ddc3d4bf2a3bf916e6b191b9024ed757d9d
verdict: approve
---

# PR Review: fix(dbt): topic_place_meeting reads the same meetings as topic_meeting_year

## Summary

Automated review (#648) for PR #3798 on `fix/3716-topic-place-meeting-same-meetings`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/int_topic_meeting_key.sql`
- `dbt_project/models/marts/_schema_topic_place_meeting.yml`
- `dbt_project/models/marts/topic_meeting_year.sql`
- `dbt_project/models/marts/topic_place_meeting.sql`
- `dbt_project/models/marts/topic_place_reading.sql`
- `dbt_project/tests/assert_topic_place_meeting_within_topic_meeting_year.sql`
- `web_docs/docs/development/meeting-reading-tables.md`

## CI Status

See the PR checks on `065c9ddc3d4b`.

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
