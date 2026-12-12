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
