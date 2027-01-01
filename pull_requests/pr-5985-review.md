---
pr: 5985
branch: fix/5984-gov-website-overrides
title: "fix(places): 92 governments get their current .gov address"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: 0cc6dc46a29f440a719c6fd7fbf5e6733392956c
verdict: approve
---

# PR Review: fix(places): 92 governments get their current .gov address

## Summary

Automated review (#648) for PR #5985 on `fix/5984-gov-website-overrides`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/seeds/jurisdiction_website_url_overrides.csv`
- `pull_requests/pr-5985-review.md`
- `tests/test_jurisdiction_website_url_overrides_seed.py`

## CI Status

See the PR checks on `0cc6dc46a29f`.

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
