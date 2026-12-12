---
pr: 3324
branch: fix/3011-school-board-out-of-dc
title: "fix(privacy): keep school board recordings off the data center pages with one rule (#3011)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 24d8c8c7787c2bdd19af17383913e12e9863a429
verdict: approve
---

# PR Review: fix(privacy): keep school board recordings off the data center pages with one rule (#3011)

## Summary

Automated review (#648) for PR #3324 on `fix/3011-school-board-out-of-dc`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_schema_int_school_board_recording.yml`
- `dbt_project/models/intermediate/int_school_board_recording.sql`
- `dbt_project/models/intermediate/trending_terms/int_trending_term__meeting.sql`
- `dbt_project/models/marts/data_center_comment.sql`
- `dbt_project/models/marts/data_center_meeting_mention.sql`
- `dbt_project/models/marts/data_center_openpublica_comment.sql`
- `dbt_project/models/marts/meeting_speaker_intro.sql`
- `dbt_project/tests/assert_school_board_recording_held_out_of_data_center.sql`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `24d8c8c7787c`.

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

## Coordinator review

- I posted the Contract line on #3011, dated, before the first commit. I checked the catches against the warehouse by hand:
  - title matches sampled: all school committees and boards of education;
  - all 56 channel matches sit on school district channels (Chicago BOE, Brownsville ISD, Dallas ISD, Bibb County BOE, Montgomery Public Schools).
- Known, deliberate over-exclusion: the existing "student" wording holds out 111 council sessions with students in them, on the cautious side of AGENTS.md "Minors and students". It is written in the PR body.
- Named models only, row counts in the PR. The held-out test passes. No served columns change, so no ODCS change. The chain from `meeting_speaker_intro` is not rebuilt here; that is follow-up #3322.
- verdict: approve
