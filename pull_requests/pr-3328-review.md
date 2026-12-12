---
pr: 3328
branch: fix/2161-positions-who
title: "fix(stories): the Who spoke screen names voting officials under Compare: Officials (#2161)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: e76803cd61deaa8b539d3598aa5cd8576bfd8352
verdict: approve
---

# PR Review: fix(stories): the Who spoke screen names voting officials under Compare: Officials (#2161)

## Summary

Automated review (#648) for PR #3328 on `fix/2161-positions-who`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/TopicPositionsBreakdown.allSides.test.tsx`
- `web_app/src/components/stance/TopicPositionsBreakdown.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/positionsScreen.test.ts`
- `web_app/src/utils/positionsScreen.ts`
- `web_app/src/utils/storyCaption.ts`
- `web_docs/docs/development/story-captions.md`

## CI Status

See the PR checks on `e76803cd61de`.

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

## Coordinator review

- My own change, so I am reviewing my own work here. Under `side=council` the positions screen and its bars now take main's `Who` and say "voting officials". The new tests assert that no "public" appears under council, and that the public and all wording is unchanged.
- The headline wording moved into `utils/positionsScreen.ts` with no change for public and all; the existing TopicStory tests (1,366 in src/pages and src/utils) still pass. "Officials in [Place] are divided" matches the title wording #3327 introduced.
- The `allSides` prop is kept as the older form of `who="all"`, so the one other caller (its test) is unchanged.
- verdict: approve
