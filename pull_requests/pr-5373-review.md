---
pr: 5373
branch: fix/5346-dedup-stories-and-pictures
title: "fix(web_app): deduplicate stories and vary card pictures on town pages (#5346)"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: 3efcecae3fcd4ca6e6dd79191e53ff2dfc6349a5
verdict: approve
---

# PR Review: fix(web_app): deduplicate stories and vary card pictures on town pages (#5346)

## Summary

Automated review (#648) for PR #5373 on `fix/5346-dedup-stories-and-pictures`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeYourTown.tsx`
- `web_app/src/components/place/StoryCard.tsx`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_app/src/pages/town/TownPublicSafety.tsx`
- `web_app/src/pages/town/dedupStoriesAndPictures.test.tsx`
- `web_app/src/utils/storyPictures.ts`
- `web_app/src/utils/townFront.ts`

## CI Status

See the PR checks on `3efcecae3fcd`.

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
