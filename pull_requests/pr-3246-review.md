---
pr: 3246
branch: fix/3229-place-and-turn-temp
title: "fix(dbt): place LocalView meeting reads where the topic maps do; meeting_reading_turn builds under the temp limit"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: fe095a4dfb15a5dba519cd425d5fb6358f162b47
verdict: approve
---

# PR Review: fix(dbt): place LocalView meeting reads where the topic maps do; meeting_reading_turn builds under the temp limit

## Summary

Automated review (#648) for PR #3246 on `fix/3229-place-and-turn-temp`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/meeting_reading.odcs.yaml`
- `dbt_project/models/marts/_schema_meeting_reading.yml`
- `dbt_project/models/marts/meeting_reading.sql`
- `dbt_project/models/marts/meeting_reading_turn.sql`
- `dbt_project/tests/assert_meeting_reading_placed_where_topic_maps_are.sql`
- `web_docs/docs/development/meeting-reading-tables.md`

## CI Status

See the PR checks on `fe095a4dfb15`.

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
