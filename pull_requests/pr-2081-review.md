---
pr: 2081
branch: fix/2030-exclude-student-event-videos
title: "fix(privacy): exclude student-event videos from outcome/timeline lists and count marts"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: f54fa3967df42db2887455d1c1559924371cec61
verdict: approve
---

# PR Review: fix(privacy): exclude student-event videos from outcome/timeline lists and count marts

## Summary

Automated review (#648) for PR #2081 on `fix/2030-exclude-student-event-videos`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_outcomes.py`
- `api/routes/topic_timeline.py`
- `api/student_events.py`
- `dbt_project/models/intermediate/int_browse_entity_transcripts.sql`
- `dbt_project/models/marts/topic_meeting_year.sql`
- `dbt_project/models/marts/topic_place_meeting.sql`
- `tests/db/test_student_event_exclusions_2030.py`
- `tests/test_api_topic_outcomes.py`
- `tests/test_api_topic_timeline.py`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `f54fa3967df4`.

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
