---
pr: 4186
branch: docs/4185-intermediate-1
title: "docs(dbt): describe columns of 44 intermediate models (#4185, part 1)"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: f3eb1b31d1a42d59bb55b379c7edcbc1d91b9f42
verdict: approve
---

# PR Review: docs(dbt): describe columns of 44 intermediate models (#4185, part 1)

## Summary

Automated review (#648) for PR #4186 on `docs/4185-intermediate-1`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_schema_int_civic.yml`
- `dbt_project/models/intermediate/_schema_int_data_center_openpublica.yml`
- `dbt_project/models/intermediate/_schema_int_data_centers.yml`
- `dbt_project/models/intermediate/_schema_int_event_documents__source.yml`
- `dbt_project/models/intermediate/_schema_int_event_youtube__jurisdiction_resolved.yml`
- `dbt_project/models/intermediate/_schema_int_events_localview_enriched.yml`
- `dbt_project/models/intermediate/_schema_int_meeting_copy.yml`
- `dbt_project/models/intermediate/_schema_int_news_item__place.yml`
- `dbt_project/models/intermediate/_schema_int_openpublica_summary.yml`
- `dbt_project/models/intermediate/_schema_int_openpublica_summary_topic.yml`
- `dbt_project/models/intermediate/_schema_int_preferred_event_analysis.yml`
- `dbt_project/models/intermediate/_schema_int_topic_place_reason.yml`
- `dbt_project/models/intermediate/_schema_int_weekly_edition.yml`
- `dbt_project/models/intermediate/policy_questions/_intermediate_policy_questions.yml`
- `dbt_project/models/intermediate/trending_terms/_schema_trending_terms.yml`
- `dbt_project/models/marts/_schema_local_legislation.yml`

## CI Status

See the PR checks on `f3eb1b31d1a4`.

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
