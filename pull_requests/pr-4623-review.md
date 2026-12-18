---
pr: 4623
branch: feat/4577-weekly-coming-up-time-room
title: "feat(editions): Our Town Weekly's Coming up lines carry the meeting's start time and room"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 550dbf0661f975417670a86376ab01fd3cb044ef
verdict: approve
---

# PR Review: feat(editions): Our Town Weekly's Coming up lines carry the meeting's start time and room

## Summary

Automated review (#648) for PR #4623 on `feat/4577-weekly-coming-up-time-room`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/editions.py`
- `dbt_project/contracts/weekly_edition_item.odcs.yaml`
- `dbt_project/models/intermediate/_schema_int_weekly_edition.yml`
- `dbt_project/models/intermediate/int_weekly_edition__source.sql`
- `dbt_project/models/marts/_schema_weekly_edition.yml`
- `dbt_project/models/marts/weekly_edition_item.sql`
- `tests/test_api_editions.py`
- `web_app/src/components/PlacePaper.test.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/ThisWeek.test.tsx`
- `web_app/src/pages/ThisWeek.tsx`
- `web_docs/docs/development/weekly-edition-design.md`

## CI Status

See the PR checks on `550dbf0661f9`.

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
