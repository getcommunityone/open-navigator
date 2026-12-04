---
pr: 1767
branch: fix/1359-phone-fit-last-stage
title: "fix(stories): on a phone every story screen fits above the bottom bar"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: bd6cc44c437a2f33ce321c67dee89bbaae755b6b
verdict: approve
---

# PR Review: fix(stories): on a phone every story screen fits above the bottom bar

## Summary

Automated review (#648) for PR #1767 on `fix/1359-phone-fit-last-stage`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/OutcomesChain.tsx`
- `web_app/src/components/stance/TimelineChart.tsx`
- `web_app/src/components/stance/chartFitHeight.test.ts`
- `web_app/src/components/stance/chartFitHeight.ts`
- `web_app/src/components/stance/fitParts.test.ts`
- `web_app/src/components/stance/fitParts.ts`
- `web_app/src/components/stance/useChartWidth.ts`
- `web_app/src/components/stance/useScreenFit.ts`
- `web_docs/docs/development/site-usability-refactor-design.md`
- `web_docs/docs/development/story-vote-direction-and-phone-fit.md`

## CI Status

See the PR checks on `bd6cc44c437a`.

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
