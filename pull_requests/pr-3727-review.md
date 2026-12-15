---
pr: 3727
branch: fix/3178-topic-place-meeting-align
title: "fix(dbt): align topic_place_meeting with topic_meeting_year sources and deduplication"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: e327e455a44fc37961ce41423c5776da0c1a8518
verdict: approve
---

# PR Review: fix(dbt): align topic_place_meeting with topic_meeting_year sources and deduplication

## Summary

Automated review (#648) for PR #3727 on `fix/3178-topic-place-meeting-align`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/topic_place_meeting.odcs.yaml`
- `dbt_project/models/marts/_schema_topic_place_meeting.yml`
- `dbt_project/models/marts/topic_place_meeting.sql`
- `dbt_project/tests/assert_topic_place_meeting_within_topic_meeting_year.sql`
- `pull_requests/pr-3727-review.md`
- `tests/db/test_student_event_exclusions_2030.py`
- `web_docs/docs/development/meeting-reading-tables.md`

## CI Status

See the PR checks on `e327e455a44f`.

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

2026-12-15, taken over after Antigravity stopped.

- Fixed: the student-event check used `IN (a, b)` inside one `NOT EXISTS`, the shape behind the 9-hour build (#3697). It
  is now two plain `NOT EXISTS`, as in `topic_meeting_year`.
- Fixed: the pick between copies of one meeting had no final tie-break, so a rebuild could change it. It now ends on
  `video_id`, as `topic_meeting_year` does.
- Sources, date rules and the `excluded_no_item` filter match `topic_meeting_year`. No blocking findings.
