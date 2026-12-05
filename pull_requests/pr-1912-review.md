---
pr: 1912
branch: perf/1757-wide-story-rebuilds
title: "perf(stories): a wide story drops its empty screens in one step instead of rebuilding for each"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 288d2d1b80857c13c6c46ab2e3bda98df37490a5
verdict: approve
---

# PR Review: perf(stories): a wide story drops its empty screens in one step instead of rebuilding for each

## Summary

Automated review (#648) for PR #1912 on `perf/1757-wide-story-rebuilds`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/story-load-steady.check.mjs`
- `web_app/src/hooks/useMediaQuery.ts`
- `web_app/src/hooks/useSettledScreens.ts`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/settleScreens.test.ts`
- `web_app/src/utils/settleScreens.ts`
- `web_docs/docs/development/story-vote-direction-and-phone-fit.md`

## CI Status

See the PR checks on `288d2d1b8085`.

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
