---
pr: 5860
branch: fix/5834-reels-search-desktop
title: "fix(reels): search uses the whole page on a computer, starting on the reader's own town"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: cbe2be0863ea3643471cb78672e474039efeb104
verdict: approve
---

# PR Review: fix(reels): search uses the whole page on a computer, starting on the reader's own town

## Summary

Automated review (#648) for PR #5860 on `fix/5834-reels-search-desktop`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/assets/5834/computer-topic.png`
- `pull_requests/assets/5834/computer.png`
- `pull_requests/assets/5834/phone.png`
- `web_app/src/components/reels/ReelSearch.tsx`
- `web_app/src/components/reels/ReelStage.fileClip.test.tsx`
- `web_app/src/components/reels/ReelStage.topicClip.test.tsx`
- `web_app/src/components/reels/ReelStage.tsx`
- `web_app/src/components/reels/ReelStill.tsx`
- `web_app/src/components/reels/ReelSwipe.tsx`
- `web_app/src/components/reels/ReelsStrip.tsx`
- `web_app/src/components/reels/map/MomentRow.tsx`
- `web_app/src/lib/youtubeThumbnail.test.ts`
- `web_app/src/lib/youtubeThumbnail.ts`
- `web_app/src/pages/ReelsPage.actions.test.tsx`
- `web_app/src/pages/ReelsPage.choice.test.tsx`
- `web_app/src/pages/ReelsPage.test.tsx`
- `web_app/src/pages/ReelsPage.tsx`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `cbe2be0863ea`.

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
