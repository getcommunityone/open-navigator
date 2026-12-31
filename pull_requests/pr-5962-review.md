---
pr: 5962
branch: feat/5900-reels-next-clip
title: "feat(web_app): Reels play on by themselves and swipe by meeting"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: ac2d9f2479ec60a7f61f696617532ea9f1aa53fd
verdict: approve
---

# PR Review: feat(web_app): Reels play on by themselves and swipe by meeting

## Summary

Automated review (#648) for PR #5962 on `feat/5900-reels-next-clip`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/reels/ClipEnd.test.tsx`
- `web_app/src/components/reels/ClipEnd.tsx`
- `web_app/src/components/reels/FileReelPlayer.skip.test.tsx`
- `web_app/src/components/reels/FileReelPlayer.tsx`
- `web_app/src/components/reels/ReelPager.tsx`
- `web_app/src/components/reels/ReelStage.fileClip.test.tsx`
- `web_app/src/components/reels/ReelStage.tsx`
- `web_app/src/components/reels/ReelSwipe.tsx`
- `web_app/src/components/reels/reelSwipe.css`
- `web_app/src/components/reels/reelSwipe.test.tsx`
- `web_app/src/components/reels/useCardSwipe.ts`
- `web_app/src/components/reels/useClipPlayer.test.ts`
- `web_app/src/components/reels/useClipPlayer.ts`
- `web_app/src/components/reels/wholeMeeting.test.tsx`
- `web_app/src/pages/ReelsPage.tsx`
- `web_app/src/utils/meetingTrack.ts`
- `web_app/src/utils/reelChoice.test.ts`
- `web_app/src/utils/reelChoice.ts`
- `web_app/src/utils/reels.test.ts`
- `web_app/src/utils/reels.ts`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `ac2d9f2479ec`.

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
