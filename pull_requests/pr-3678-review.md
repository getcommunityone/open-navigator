---
pr: 3678
branch: perf/2848-recorded-meeting-year-on-int
title: "perf(dbt): recorded_meeting_year reads int_recorded_meeting; staging tests text from a 256-char slice"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: cbc5b6675ebaf6719c27d1c2e9dcfda824555c69
verdict: approve
---

# PR Review: perf(dbt): recorded_meeting_year reads int_recorded_meeting; staging tests text from a 256-char slice

## Summary

Automated review (#648) for PR #3678 on `perf/2848-recorded-meeting-year-on-int`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.claude/commands/nightly-crawl.md`
- `dbt_project/models/intermediate/int_recorded_meeting.sql`
- `dbt_project/models/marts/recorded_meeting_year.sql`
- `dbt_project/models/staging/stg_bronze_event_youtube_transcript.sql`

## CI Status

See the PR checks on `cbc5b6675eba`.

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
