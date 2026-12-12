---
pr: 3314
branch: fix/3313-spoke-test-counts
title: "fix(web_app): spokeFilter test stand-in carries votes_split and votes_unanimous (#3313)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 0ede3bc02dc29ed75ff80574b434ebeefa454e68
verdict: approve
---

# PR Review: fix(web_app): spokeFilter test stand-in carries votes_split and votes_unanimous (#3313)

## Summary

Automated review (#648) for PR #3314 on `fix/3313-spoke-test-counts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/spokeFilter.test.tsx`

## CI Status

See the PR checks on `0ede3bc02dc2`.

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

## Coordinator review

- Test-only fix: adds the two count fields #3306 made required to the spokeFilter test stand-in. No served code changes. It unblocks main CI (Frontend Build, API Types).
- tsc clean; spokeFilter 18/18.

Verdict: **approve**.
