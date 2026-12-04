---
pr: 1816
branch: fix/1771-gate-ai-read-meetings
title: "fix(dbt): videos of channels flagged as not a government's never become served meetings"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: cafc3e3e0fb4ccbb84198fdfebc96b32446f6b14
verdict: request-changes
---

# PR Review: fix(dbt): videos of channels flagged as not a government's never become served meetings

## Summary

Automated review (#648) for PR #1816 on `fix/1771-gate-ai-read-meetings`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_schema_int_youtube_gated.yml`
- `dbt_project/models/intermediate/int_event_youtube__jurisdiction_resolved.sql`
- `dbt_project/models/intermediate/int_youtube_gated_channel.sql`
- `dbt_project/models/intermediate/int_youtube_gated_video.sql`
- `dbt_project/models/marts/event_analysis_provenance.sql`
- `dbt_project/models/marts/event_meeting.sql`
- `dbt_project/models/marts/event_organization.sql`
- `dbt_project/models/marts/event_youtube_with_jurisdiction.sql`
- `dbt_project/tests/assert_event_meeting_excludes_gated_youtube_channels.sql`
- `packages/ingestion/src/ingestion/youtube/purge_gated_meetings.py`
- `packages/ingestion/tests/test_purge_gated_meetings.py`
- `web_docs/docs/development/youtube-junk-channel-gate.md`

## CI Status

See the PR checks on `cafc3e3e0fb4`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: **findings**
- Fabricated data / personal / destructive: see findings

## Strengths

- (blocked on scan findings below)

## Findings

### 🔴 Blocking (Critical)

- Possible secret or credential pattern matched: `(?i)postgres(ql)?://[^:\s]+:[^@\s]+@…`

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**request-changes**
