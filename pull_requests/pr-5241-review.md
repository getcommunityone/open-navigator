---
pr: 5241
branch: fix/3010-copies-in-comment-marts
title: "fix(meetings): count comments and data center meetings from one recording (#3010)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 125d3310e22361c028fabc24634d45bf311a3448
verdict: approve
---

# PR Review: fix(meetings): count comments and data center meetings from one recording (#3010)

## Summary

Automated review (#648) for PR #5241 on `fix/3010-copies-in-comment-marts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_schema_int_meeting_copy.yml`
- `dbt_project/models/intermediate/int_meeting_copy__youtube_direct.sql`
- `dbt_project/models/marts/_schema_data_center_meeting_lean.yml`
- `dbt_project/models/marts/_schema_data_center_meeting_mention.yml`
- `dbt_project/models/marts/data_center_meeting_lean.sql`
- `dbt_project/models/marts/data_center_meeting_mention.sql`
- `dbt_project/models/marts/meeting_comment.sql`
- `dbt_project/models/marts/student_event_video.sql`
- `dbt_project/tests/assert_comments_and_data_center_meetings_counted_once_3010.sql`
- `pull_requests/pr-5241-review.md`
- `web_docs/docs/development/trend-measures.md`

## CI Status

See the PR checks on `125d3310e223`.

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
