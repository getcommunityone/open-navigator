---
pr: 6105
branch: fix/6103-my-block-default
title: "fix(web_app): signed in, My block is where Reels starts too, and Home asks for it (#6103)"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: github-actions
head_sha: a293ee41e648a8d49ef9415aa81bbd892b4077d3
verdict: approve
---

# PR Review: fix(web_app): signed in, My block is where Reels starts too, and Home asks for it (#6103)

## Summary

Automated review (#648) for PR #6105 on `fix/6103-my-block-default`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/CLAUDE.md`
- `web_app/src/components/NeighborhoodFollow.test.tsx`
- `web_app/src/components/NeighborhoodFollow.tsx`
- `web_app/src/components/feed/BlockPrompt.tsx`
- `web_app/src/components/feed/Feed.test.tsx`
- `web_app/src/components/feed/Feed.tsx`
- `web_app/src/components/feed/HomeFeed.tsx`
- `web_app/src/components/reels/ReelsStrip.test.tsx`
- `web_app/src/components/reels/ReelsStrip.tsx`
- `web_app/src/pages/HomeV9.tsx`
- `web_app/src/pages/NearHomePage.tsx`
- `web_app/src/pages/ReelsPage.test.tsx`
- `web_app/src/pages/ReelsPage.tsx`
- `web_app/src/utils/reels.ts`
- `web_docs/docs/development/home-decisions-first.md`
- `web_docs/docs/development/privacy-and-data-ethics.md`
- `web_docs/docs/development/reels-design.md`
- `web_docs/docs/development/site-map.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `a293ee41e648`.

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
