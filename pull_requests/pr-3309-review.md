---
pr: 3309
branch: feat/3307-spoke-filter
title: "feat(home): click spoke for / spoke against to filter the map and list those comments (#3307)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 6dbd77062c22ca3b6d9c5eed075d76b70037d0cc
verdict: approve
---

# PR Review: feat(home): click spoke for / spoke against to filter the map and list those comments (#3307)

## Summary

Automated review (#648) for PR #3309 on `feat/3307-spoke-filter`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/ReadsSummary.tsx`
- `web_app/src/components/home/SidesKpiRow.tsx`
- `web_app/src/components/home/compareLayers.ts`
- `web_app/src/components/home/questionReads.ts`
- `web_app/src/components/home/spokeFilter.test.tsx`
- `web_app/src/components/home/topicMapProps.tsx`
- `web_app/src/hooks/useQuestionReads.tsx`
- `web_docs/docs/development/map-colour-rule.md`

## CI Status

See the PR checks on `6dbd77062c22`.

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
