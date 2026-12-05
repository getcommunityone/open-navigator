---
pr: 1841
branch: fix/1840-map-key-neutral
title: "fix(stories): the state map's key says Neutral, and the grey meetings scale moves into \"How to read this map\""
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 5b40517f5cbeb66959c03235800dc62a1ab4a0b4
verdict: approve
---

# PR Review: fix(stories): the state map's key says Neutral, and the grey meetings scale moves into "How to read this map"

## Summary

Automated review (#648) for PR #1841 on `fix/1840-map-key-neutral`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/chart/ChartFrame.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/countyMapKey.test.ts`
- `web_app/src/components/stance/countyMapKey.ts`
- `web_app/src/styles/stance.css`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `5b40517f5cbe`.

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
