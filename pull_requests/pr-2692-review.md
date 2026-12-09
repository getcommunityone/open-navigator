---
pr: 2692
branch: fix/2690-stg-youtube-view-count-bigint
title: "fix(dbt): stg_youtube__event view_count contract is bigint, matching bronze"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 648645ed24b30175b15fb26006427fbc1718773e
verdict: approve
---

# PR Review: fix(dbt): stg_youtube__event view_count contract is bigint, matching bronze

## Summary

Automated review (#648) for PR #2692 on `fix/2690-stg-youtube-view-count-bigint`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/staging/_schema_stg_youtube.yml`

## CI Status

See the PR checks on `648645ed24b3`.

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
