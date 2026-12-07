---
pr: 2361
branch: feat/2317-place-meeting-mention
title: "feat(dbt): link meetings to the shelters and food pantries they name"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 59ab4017e77029de3c5c63ab16a5d66693d7d2a2
verdict: approve
---

# PR Review: feat(dbt): link meetings to the shelters and food pantries they name

## Summary

Automated review (#648) for PR #2361 on `feat/2317-place-meeting-mention`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/homeless_help_regex.sql`
- `dbt_project/models/intermediate/shelters/_schema_int_homeless_transcript.yml`
- `dbt_project/models/intermediate/shelters/int_homeless_transcript__passage.sql`
- `dbt_project/models/marts/_schema_place_meeting_mention.yml`
- `dbt_project/models/marts/place_meeting_mention.sql`
- `dbt_project/models/staging/shelters/_schema_stg_homeless_transcript.yml`
- `dbt_project/models/staging/shelters/stg_event_youtube_transcript__homeless.sql`
- `web_docs/docs/data-sources/homeless-resources.md`
- `web_docs/docs/development/place-meeting-mention-design.md`

## CI Status

See the PR checks on `59ab4017e770`.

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
