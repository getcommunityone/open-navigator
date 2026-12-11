---
pr: 3210
branch: fix/3191-redact-name-words
title: "fix(dbt): transcript filter redacts the name words instead of hiding whole sentences (#3191)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: ec07c9deafda03ca2430d9944bc2224448a55d5e
verdict: approve
---

# PR Review: fix(dbt): transcript filter redacts the name words instead of hiding whole sentences (#3191)

## Summary

Automated review (#648) for PR #3210 on `fix/3191-redact-name-words`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/meeting_reading_turn.odcs.yaml`
- `dbt_project/macros/meeting_reading_name_filter.sql`
- `dbt_project/macros/meeting_reading_turn_filter.sql`
- `dbt_project/models/marts/_schema_meeting_reading.yml`
- `dbt_project/models/marts/meeting_reading_side.sql`
- `dbt_project/models/marts/meeting_reading_turn.sql`
- `dbt_project/tests/assert_meeting_reading_name_filter_fixtures.sql`
- `dbt_project/tests/assert_meeting_reading_turn_filter_fixtures.sql`
- `web_app/src/components/SpeakerTurnTranscript.test.tsx`
- `web_app/src/components/SpeakerTurnTranscript.tsx`
- `web_docs/docs/development/meeting-reading-tables.md`

## CI Status

See the PR checks on `ec07c9deafda`.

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
