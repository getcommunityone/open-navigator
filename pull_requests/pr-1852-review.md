---
pr: 1852
branch: feat/1850-promote-themes
title: "feat(data): promote 27 CivicSearch decision themes to curated topics 100117-100143"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 9cc1b1486185f6de1b69c8e7a457011b6ba21a4b
verdict: approve
---

# PR Review: feat(data): promote 27 CivicSearch decision themes to curated topics 100117-100143

## Summary

Automated review (#648) for PR #1852 on `feat/1850-promote-themes`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/dbt_project.yml`
- `dbt_project/seeds/curated_topics.csv`
- `dbt_project/seeds/schema.yml`
- `packages/llm/src/llm/typesafe/propositions.py`

## CI Status

See the PR checks on `9cc1b1486185`.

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
