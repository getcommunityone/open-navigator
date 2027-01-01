---
pr: 5985
branch: fix/5984-gov-website-overrides
title: "fix(places): 92 governments get their current .gov address"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: ed25213212ee368f5d3891c9d82db3a89f97d5c6
verdict: approve
---

# PR Review: fix(places): 92 governments get their current .gov address

## Summary

Automated review (#648) for PR #5985 on `fix/5984-gov-website-overrides`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/seeds/jurisdiction_website_url_overrides.csv`
- `tests/test_jurisdiction_website_url_overrides_seed.py`

## CI Status

See the PR checks on `ed25213212ee`.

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
