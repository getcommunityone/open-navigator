---
pr: 5762
branch: fix/5760-agenda-listed-twice
title: "fix(dbt): a town's list shows a recorded meeting once, not again as its agenda (#5760)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: fb32e469190d458aedaf091fcf962763bb43e40f
verdict: approve
---

# PR Review: fix(dbt): a town's list shows a recorded meeting once, not again as its agenda (#5760)

## Summary

Automated review (#648) for PR #5762 on `fix/5760-agenda-listed-twice`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/place_platform_meeting.sql`
- `dbt_project/tests/assert_place_platform_meeting_not_a_listed_meeting.sql`
- `web_docs/docs/development/whats-new-recent-meetings.md`

## CI Status

See the PR checks on `fb32e469190d`.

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
