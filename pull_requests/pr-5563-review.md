---
pr: 5563
branch: feat/5562-near-home-block
title: "feat(places): show readers their census tract and block on Near home"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: 8b6d75195bf073dde21a772a0a02355822cc78a8
verdict: approve
---

# PR Review: feat(places): show readers their census tract and block on Near home

## Summary

Automated review (#648) for PR #5563 on `feat/5562-near-home-block`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/near_home.py`
- `tests/test_api_near_home_4216.py`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/NearHomePage.test.tsx`
- `web_app/src/pages/NearHomePage.tsx`
- `web_app/src/utils/nearHome.ts`
- `web_docs/docs/development/privacy-and-data-ethics.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `8b6d75195bf0`.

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
