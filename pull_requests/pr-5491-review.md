---
pr: 5491
branch: feat/5489-home-weekly-sample-link
title: "feat(home): a See a sample link beside the weekly email button, opening a real edition (#5489)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: 036076c3ea7384546e0bfd63707ceef55cb2a23d
verdict: approve
---

# PR Review: feat(home): a See a sample link beside the weekly email button, opening a real edition (#5489)

## Summary

Automated review (#648) for PR #5491 on `feat/5489-home-weekly-sample-link`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/editions.py`
- `tests/test_api_editions.py`
- `web_app/src/api/editions.ts`
- `web_app/src/components/home/HomeHero.test.tsx`
- `web_app/src/components/home/HomeHero.tsx`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/rate-limits.md`
- `web_docs/docs/development/top-navigation-decision.md`
- `web_docs/docs/development/weekly-edition-design.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `036076c3ea73`.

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
