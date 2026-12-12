---
pr: 3325
branch: fix/3009-not-a-meeting-out-of-dc
title: "fix(data-centers): recaps, highlight reels, news and ceremonies are not counted as meetings (#3009)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: c750e8e2cd73d07bb5f7893c834bb9da3e475927
verdict: approve
---

# PR Review: fix(data-centers): recaps, highlight reels, news and ceremonies are not counted as meetings (#3009)

## Summary

Automated review (#648) for PR #3325 on `fix/3009-not-a-meeting-out-of-dc`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_schema_int_not_a_meeting_recording.yml`
- `dbt_project/models/intermediate/int_not_a_meeting_recording.sql`
- `dbt_project/models/marts/data_center_comment.sql`
- `dbt_project/models/marts/data_center_meeting_mention.sql`
- `dbt_project/models/marts/data_center_meeting_position.sql`
- `dbt_project/models/marts/data_center_openpublica_comment.sql`
- `dbt_project/models/marts/meeting_comment.sql`
- `dbt_project/tests/assert_not_a_meeting_recording_held_out_of_data_center.sql`
- `web_docs/docs/development/data-center-meeting-lean.md`

## CI Status

See the PR checks on `c750e8e2cd73`.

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

- I posted the Contract line on #3009, dated, before the first commit.
- Two judgement calls from the sub-agent are kept, and written in the PR body: recaps of meetings stay out, and `other_no_body` adds 8 videos the screen had already judged not meetings.
- I checked `meeting_comment`'s new `NOT IN` filter for null safety: the model's `video_id` is `not_null` (tested and filtered), and `meeting_comment` has 0 rows with a null `video_id`, so no row is dropped by accident.
- I rebuilt `meeting_comment` (named model only) so its test passes before merge: 252,264 → 251,955, exactly the 309 held-out rows. PASS=26.
- verdict: approve
