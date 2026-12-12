---
pr: 3341
branch: fix/3322-school-board-hold-out
title: "fix(privacy): hold school board recordings out of meeting_comment and passage speakers (#3322)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: d8cfac40a744a60d961caf2d20bfde52a6c6faff
verdict: approve
---

# PR Review: fix(privacy): hold school board recordings out of meeting_comment and passage speakers (#3322)

## Summary

Automated review (#648) for PR #3341 on `fix/3322-school-board-hold-out`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/meeting_comment.sql`
- `dbt_project/models/marts/meeting_passage_speaker.sql`
- `dbt_project/tests/assert_school_board_recording_held_out_of_data_center.sql`

## CI Status

See the PR checks on `d8cfac40a744`.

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
