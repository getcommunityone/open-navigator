---
pr: 5908
branch: feat/5903-platform-speaker-names
title: "feat(llm): name the voices in platform transcripts, officials in full and residents as First L. (#5903)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 584d99fbff1bc335c91541fd1ca49d6af82af58c
verdict: approve
---

# PR Review: feat(llm): name the voices in platform transcripts, officials in full and residents as First L. (#5903)

## Summary

Automated review (#648) for PR #5908 on `feat/5903-platform-speaker-names`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_platform_meeting_speaker.yml`
- `dbt_project/models/marts/platform_meeting.sql`
- `dbt_project/models/marts/platform_meeting_speaker.sql`
- `dbt_project/models/staging/_schema_stg_platform_meetings.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_platform_speaker_name.sql`
- `dbt_project/tests/assert_platform_speakers_not_on_agenda_are_shortened.sql`
- `packages/llm/src/llm/platform_speakers/__init__.py`
- `packages/llm/src/llm/platform_speakers/agenda_officials.py`
- `packages/llm/src/llm/platform_speakers/naming.py`
- `packages/llm/src/llm/platform_speakers/run.py`
- `packages/llm/tests/test_platform_speakers_5903.py`
- `pull_requests/pr-5908-review.md`
- `web_docs/docs/development/meeting-platform-readers.md`

## CI Status

See the PR checks on `584d99fbff1b`.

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
