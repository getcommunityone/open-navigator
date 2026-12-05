---
pr: 1882
branch: fix/1850-keyword-false-hits
title: "fix(data): drop over-broad curated keywords found by the per-phrase count"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: c5ba4be2bdf15ea1424fe4123e8e8942baf01d1e
verdict: approve
---

# PR Review: fix(data): drop over-broad curated keywords found by the per-phrase count

## Summary

Automated review (#648) for PR #1882 on `fix/1850-keyword-false-hits`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/seeds/curated_topics.csv`

## CI Status

See the PR checks on `c5ba4be2bdf1`.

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
