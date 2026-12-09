---
pr: 2700
branch: feat/2699-analysis-model-rank
title: "feat(dbt): rank analysis models per meeting and serve only the best one"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: ac2f958914cc6378b4e27f589780b875147003f2
verdict: approve
---

# PR Review: feat(dbt): rank analysis models per meeting and serve only the best one

## Summary

Automated review (#648) for PR #2700 on `feat/2699-analysis-model-rank`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/analysis_model_rank.sql`
- `dbt_project/models/intermediate/int_preferred_event_analysis.sql`
- `dbt_project/models/marts/event_bill.sql`
- `dbt_project/models/marts/event_decision.sql`
- `dbt_project/models/marts/event_financial_item.sql`
- `dbt_project/models/marts/event_meeting.sql`
- `dbt_project/models/marts/event_person.sql`
- `dbt_project/models/marts/event_place.sql`
- `dbt_project/models/marts/event_topic.sql`
- `dbt_project/seeds/_schema_analysis_model_rank.yml`
- `dbt_project/seeds/analysis_model_rank.csv`
- `web_docs/docs/development/analysis-model-preference.md`

## CI Status

See the PR checks on `ac2f958914cc`.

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
