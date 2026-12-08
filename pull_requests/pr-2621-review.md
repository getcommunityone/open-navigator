---
pr: 2621
branch: fix/2596-recorded-meeting-catalog
title: "fix(dbt): count recorded meetings from the same transcripts as topic counts"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 46999d0f3b0bc435bc45b0f9b37839c1895220eb
verdict: approve
---

# PR Review: fix(dbt): count recorded meetings from the same transcripts as topic counts

## Summary

Automated review (#648) for PR #2621 on `fix/2596-recorded-meeting-catalog`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/recorded_meeting_year.sql`
- `dbt_project/tests/assert_topic_meetings_within_recorded.sql`
- `web_docs/docs/development/trend-measures.md`

## CI Status

See the PR checks on `46999d0f3b0b`.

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
