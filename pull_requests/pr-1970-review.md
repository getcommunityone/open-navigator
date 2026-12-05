---
pr: 1970
branch: fix/1940-desktop-story-fit
title: "fix(stories): on a short desktop window a story screen folds extra lines behind More instead of scrolling inside itself"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: b2a2fdca0a6e2bb62e472f87075e7a5ca6a3332d
verdict: approve
---

# PR Review: fix(stories): on a short desktop window a story screen folds extra lines behind More instead of scrolling inside itself

## Summary

Automated review (#648) for PR #1970 on `fix/1940-desktop-story-fit`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/story-fit.check.mjs`
- `web_app/src/components/stance/StoryScreenFrame.tsx`
- `web_app/src/components/stance/StoryVoteScreens.tsx`
- `web_app/src/components/stance/useColumnFit.ts`
- `web_app/src/styles/stance.css`
- `web_docs/docs/development/story-vote-direction-and-phone-fit.md`

## CI Status

See the PR checks on `b2a2fdca0a6e`.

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
