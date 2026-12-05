---
pr: 1960
branch: fix/1305-non-meeting-tour-outcomes
title: "fix(stories): drop council outcome_group for virtual tours and non-meeting videos in topic_meeting_lean"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 1a58d7d45b5ff89144c9a8b123a0bacf9c59cf07
verdict: approve
---

# PR Review: fix(stories): drop council outcome_group for virtual tours and non-meeting videos in topic_meeting_lean

## Summary

Automated review (#648) for PR #1960 on `fix/1305-non-meeting-tour-outcomes`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/topic_meeting_lean.sql`
- `dbt_project/tests/assert_topic_meeting_lean_no_non_meeting_outcome.sql`
- `tests/db/test_topic_meeting_lean_non_meeting_1305.py`
- `web_docs/docs/development/topic-meeting-lean.md`

## CI Status

See the PR checks on `1a58d7d45b5f`.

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
