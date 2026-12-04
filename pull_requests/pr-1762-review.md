---
pr: 1762
branch: feat/1690-home-map-first-on-phone
title: "feat(home): on a phone the map comes first, and a state too small to tap has a button"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: 9aefc2eb2c3fe78c2368435ff736096d8238cdd3
verdict: approve
---

# PR Review: feat(home): on a phone the map comes first, and a state too small to tap has a button

## Summary

Automated review (#648) for PR #1762 on `feat/1690-home-map-first-on-phone`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/map-taps.check.mjs`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/home/SmallStateButtons.css`
- `web_app/src/components/home/SmallStateButtons.test.tsx`
- `web_app/src/components/home/SmallStateButtons.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/smallStates.test.ts`
- `web_app/src/components/home/smallStates.ts`
- `web_app/src/pages/HomeV9.tsx`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `9aefc2eb2c3f`.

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
