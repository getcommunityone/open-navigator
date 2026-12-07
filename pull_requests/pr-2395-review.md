---
pr: 2395
branch: fix/2393-drill-keeps-layer
title: "fix(maps): a drilled state keeps the locations layer and the way back is a clear button"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 5e346479f439f7263f627ffe6a44508301078f18
verdict: approve
---

# PR Review: fix(maps): a drilled state keeps the locations layer and the way back is a clear button

## Summary

Automated review (#648) for PR #2395 on `fix/2393-drill-keeps-layer`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/MapDrillBar.test.tsx`
- `web_app/src/components/stance/MapDrillBar.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/components/stance/mapLayer.test.ts`
- `web_app/src/components/stance/mapLayer.ts`
- `web_app/src/index.css`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `5e346479f439`.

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
