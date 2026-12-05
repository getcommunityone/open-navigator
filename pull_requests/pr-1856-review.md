---
pr: 1856
branch: fix/1835-map-labels-key
title: "fix(stories): every circle on a state's map has its town's name, and the empty colour says what it means"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 798640919cb063c18665affa3f4bed52e216de42
verdict: approve
---

# PR Review: fix(stories): every circle on a state's map has its town's name, and the empty colour says what it means

## Summary

Automated review (#648) for PR #1856 on `fix/1835-map-labels-key`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/countyMapKey.test.ts`
- `web_app/src/components/stance/countyMapWords.test.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `798640919cb0`.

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
