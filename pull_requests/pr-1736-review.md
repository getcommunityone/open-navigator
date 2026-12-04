---
pr: 1736
branch: fix/1708-state-view-loading-key
title: "fix(stories): a state's view shows it is loading, keeps its key in view and sets national numbers apart"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: 7fe1e07041bef6acc5ccea924381d8ba5901f193
verdict: approve
---

# PR Review: fix(stories): a state's view shows it is loading, keeps its key in view and sets national numbers apart

## Summary

Automated review (#648) for PR #1736 on `fix/1708-state-view-loading-key`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/state-view.check.mjs`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/styles/stance.css`
- `web_app/src/utils/dataStory.test.ts`
- `web_app/src/utils/dataStory.ts`
- `web_app/src/utils/heroPoints.test.ts`
- `web_app/src/utils/heroPoints.ts`
- `web_app/src/utils/placePhase.test.ts`
- `web_app/src/utils/placePhase.ts`
- `web_docs/docs/development/site-usability-refactor-design.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `7fe1e07041be`.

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
