---
pr: 5238
branch: fix/5237-topic-place-corrections
title: "fix(topics): count a meeting under its reviewed state on topic pages (#5237)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 972c6858878230cda7d43615b327ca7749e2b093
verdict: approve
---

# PR Review: fix(topics): count a meeting under its reviewed state on topic pages (#5237)

## Summary

Automated review (#648) for PR #5238 on `fix/5237-topic-place-corrections`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/keyword_topic_sync.sql`
- `dbt_project/macros/topic_link_sync.sql`
- `dbt_project/models/intermediate/_schema_int_transcript_place_correction.yml`
- `dbt_project/models/intermediate/int_transcript_keyword_topic.sql`
- `dbt_project/models/intermediate/int_transcript_place_correction.sql`
- `dbt_project/models/marts/topic_meeting.sql`
- `dbt_project/models/marts/topic_transcript_link.sql`
- `dbt_project/tests/assert_topic_meeting_state_matches_recorded.sql`
- `packages/hosting/src/hosting/topic_nightly.py`
- `pull_requests/pr-5238-review.md`
- `tests/db/test_keyword_topic_incremental_2510.py`
- `tests/db/test_topic_link_sync_4667.py`
- `web_docs/docs/development/trend-measures.md`

## CI Status

See the PR checks on `972c68588782`.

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
