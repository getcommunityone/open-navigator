---
pr: 5075
branch: fix/4841-rekey-stale-decisions
title: "fix(dbt): give the older of two decisions that share an id its own"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: github-actions
head_sha: 422e7b6c9d18ea90c063fd009da87530a8e6bbda
verdict: approve
---

# PR Review: fix(dbt): give the older of two decisions that share an id its own

## Summary

Automated review (#648) for PR #5075 on `fix/4841-rekey-stale-decisions`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/repair_reused_decision_ids.sql`
- `web_docs/docs/development/analysis-model-preference.md`

## CI Status

See the PR checks on `422e7b6c9d18`.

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
