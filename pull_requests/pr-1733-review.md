---
pr: 1733
branch: fix/1676-quote-start-seconds
title: "fix(data): a quote's start time is found in the meeting's captions when the analysis gave none"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: 62acbd601dd6942dc4a0a163d757a9fafca5a7dc
verdict: approve
---

# PR Review: fix(data): a quote's start time is found in the meeting's captions when the analysis gave none

## Summary

Automated review (#648) for PR #1733 on `fix/1676-quote-start-seconds`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/timed_transcript_cues.sql`
- `dbt_project/models/intermediate/_schema_int_data_centers.yml`
- `dbt_project/models/intermediate/int_data_center__public_comment_moment.sql`
- `dbt_project/models/intermediate/int_data_center_transcript__passage.sql`
- `dbt_project/models/marts/_schema_data_center_meeting_position.yml`
- `dbt_project/models/marts/data_center_public_comment.sql`
- `web_docs/docs/development/data-center-who-spoke-up.md`

## CI Status

See the PR checks on `62acbd601dd6`.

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
