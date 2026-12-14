---
pr: 3531
branch: fix/3530-spoke-filter-blank-map
title: "fix(map): a carried 'spoke against' filter with nobody on that side no longer blanks the map"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: bcafe7f0839c8296ee92e919d79703a59d0df72f
verdict: approve
---

# PR Review: fix(map): a carried 'spoke against' filter with nobody on that side no longer blanks the map

## Summary

Automated review (#648) for PR #3531 on `fix/3530-spoke-filter-blank-map`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/ReadsSummary.tsx`
- `web_app/src/components/home/questionReads.ts`
- `web_app/src/components/home/spokeFilter.test.tsx`
- `web_app/src/hooks/useQuestionReads.tsx`
- `web_docs/docs/development/site-look-and-navigation.md`

## CI Status

See the PR checks on `bcafe7f0839c`.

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
