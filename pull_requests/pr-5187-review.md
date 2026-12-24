---
pr: 5187
branch: feat/2297-conversion-event-daily
title: "feat(dbt): conversion_event_daily mart over bronze_conversion_event"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: a07412eee3c9e915ba974a76dbfb4939b54dd4a1
verdict: approve
---

# PR Review: feat(dbt): conversion_event_daily mart over bronze_conversion_event

## Summary

Automated review (#648) for PR #5187 on `feat/2297-conversion-event-daily`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_conversion_event_daily.yml`
- `dbt_project/models/marts/conversion_event_daily.sql`
- `dbt_project/models/staging/_sources_conversion_event.yml`
- `tests/test_conversion_event_daily_model.py`
- `web_docs/docs/development/meeting-actions-and-conversions.md`

## CI Status

See the PR checks on `a07412eee3c9`.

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
