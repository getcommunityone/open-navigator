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

## Coordinator review

Checked by the overnight coordinator (2026-12-12), on the warehouse it was built on.

- **Privacy.** Strengthens the minors rule (`AGENTS.md`, Minors and students): comments from school board recordings
  carried quoted text even with names withheld; they are now not served at all. Uses the single #3011 list, so the rule
  is the one the data center tables already follow. Nothing deleted from bronze; the rows simply aren't built into the
  served tables.
- **Effect.** `meeting_comment` 251,955 → 217,553 rows; school board rows 34,414 → 0 (verified by query). Counts that
  read `meeting_comment` (topic comment totals) fall by the same rows on their next build. The #3011 tradeoff stands:
  the "student" title wording also catches some council sessions with students present, which now lose their comments
  too, the conservative side for minors.
- **Rebuilds.** Named models only; the two stale tables found on the way (`int_trending_term__official_name`,
  `meeting_speaker_topic_side`) were rebuilt and pass. `meeting_passage_speaker` was cancelled after 90 minutes and
  keeps its 215 school board rows until its next build (#3340); the extended test reports them until then. The
  trending chain rebuild was still running when this review was written.
- **Scans.** No secrets, no fabricated values, no personal data added.

Verdict: **approve**.
