---
pr: 3253
branch: fix/3236-legistar-user-agent
title: "fix(scrapers): Legistar's API gets our User-Agent without the web address (#3236)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 12f625b2785a59cf4f93cb0696dc6a11719ae3b5
verdict: approve
---

# PR Review: fix(scrapers): Legistar's API gets our User-Agent without the web address (#3236)

## Summary

Automated review (#648) for PR #3253 on `fix/3236-legistar-user-agent`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/platforms/http.py`
- `packages/scrapers/tests/test_platforms_user_agent_3236.py`

## CI Status

See the PR checks on `12f625b2785a`.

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
