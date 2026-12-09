---
pr: 2899
branch: feat/2892-legislative-item
title: "feat(dbt): legislative_item joins bills, resolutions, ordinances and ballot measures"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 385f528bc4c4c13ed0a2b6c9c766991886cd14f1
verdict: approve
---

# PR Review: feat(dbt): legislative_item joins bills, resolutions, ordinances and ballot measures

## Summary

Automated review (#648) for PR #2899 on `feat/2892-legislative-item`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/dbt_project.yml`
- `dbt_project/models/marts/_schema_legislative_item.yml`
- `dbt_project/models/marts/legislative_item.sql`
- `dbt_project/seeds/legislative_item_status_map.csv`
- `web_docs/docs/development/legislative-item-model.md`

## CI Status

See the PR checks on `385f528bc4c4`.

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
