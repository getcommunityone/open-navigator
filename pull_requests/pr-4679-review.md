---
pr: 4679
branch: fix/4669-hammond-in-placement
title: "fix(meetings): redirect Hammond, IN meetings from Hammond, IL"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 1b59e63d0350fe6c4234c01bf623ff5b7d9b7e3d
verdict: approve
---

# PR Review: fix(meetings): redirect Hammond, IN meetings from Hammond, IL

## Summary

Automated review (#648) for PR #4679 on `fix/4669-hammond-in-placement`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_intermediate.yml`
- `dbt_project/models/intermediate/int_recorded_meeting.sql`
- `dbt_project/models/marts/place_transcribed_meeting.sql`
- `dbt_project/seeds/_schema_source_place_correction.yml`
- `dbt_project/seeds/source_place_correction.csv`
- `dbt_project/seeds/youtube_channel_attribution_override.csv`
- `dbt_project/tests/assert_place_transcribed_meeting_source_placed_names_place.sql`
- `dbt_project/tests/assert_recorded_meeting_hammond_in_4669.sql`
- `pull_requests/pr-4679-review.md`
- `web_docs/docs/development/trend-measures.md`

## CI Status

See the PR checks on `1b59e63d0350`.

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
