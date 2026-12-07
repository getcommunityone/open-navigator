---
pr: 2226
branch: feat/2205-curated-str-sources
title: "feat(data): curated short-term rental news and official pages for Washington places (#2205)"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 579948f5a97c73892caf45af50c756dcd0e2678c
verdict: approve
---

# PR Review: feat(data): curated short-term rental news and official pages for Washington places (#2205)

## Summary

Automated review (#648) for PR #2226 on `feat/2205-curated-str-sources`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_topic_source.yml`
- `dbt_project/models/marts/topic_source.sql`
- `dbt_project/models/staging/_schema_stg_curated_topic_source.yml`
- `dbt_project/models/staging/stg_curated_topic_source.sql`
- `dbt_project/seeds/_schema_curated_topic_source.yml`
- `dbt_project/seeds/curated_topic_source.csv`
- `web_docs/docs/development/short-term-rental-companies.md`

## CI Status

See the PR checks on `579948f5a97c`.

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
