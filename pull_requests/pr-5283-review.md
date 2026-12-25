---
pr: 5283
branch: fix/5281-one-story-scrollbar
title: "fix(stories): one scrollbar on a story screen, and no screen word or Sound button on its bar"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 571421daf167f659666394f587b12aeaf30370bc
verdict: approve
---

# PR Review: fix(stories): one scrollbar on a story screen, and no screen word or Sound button on its bar

## Summary

Automated review (#648) for PR #5283 on `fix/5281-one-story-scrollbar`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/ScopeBar.test.tsx`
- `web_app/src/components/stance/ScopeBar.tsx`
- `web_app/src/components/stance/StoryScreenFrame.tsx`
- `web_app/src/components/stance/StorySoundToggle.test.tsx`
- `web_app/src/components/stance/StorySoundToggle.tsx`
- `web_app/src/components/stance/oneScrollbar5281.test.tsx`
- `web_app/src/components/stance/storyNav1678.test.tsx`
- `web_app/src/components/stance/useColumnFit.ts`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/styles/stance.css`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `571421daf167`.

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
