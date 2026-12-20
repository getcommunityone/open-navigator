---
pr: 4911
branch: fix/4893-this-week-headline-links
title: "fix(this-week): open our pages from edition headlines, never the source site"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: d9374f48ed6386bffd8e175eec0275277f1042f7
verdict: approve
---

# PR Review: fix(this-week): open our pages from edition headlines, never the source site

## Summary

Automated review (#648) for PR #4911 on `fix/4893-this-week-headline-links`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/pages/ThisWeek.test.tsx`
- `web_app/src/pages/ThisWeek.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_app/src/utils/townFront.ts`

## CI Status

See the PR checks on `d9374f48ed63`.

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
