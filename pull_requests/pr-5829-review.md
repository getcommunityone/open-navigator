---
pr: 5829
branch: fix/5824-meeting-card-pictures
title: "fix(web_app): meeting cards with no video get a picture, and Disputed decisions widens on its own"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 6194a1eb5b78d72dd2b76f2f0b6fa45b3b510c20
verdict: approve
---

# PR Review: fix(web_app): meeting cards with no video get a picture, and Disputed decisions widens on its own

## Summary

Automated review (#648) for PR #5829 on `fix/5824-meeting-card-pictures`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/assets/5824/h-pc-disputed.png`
- `pull_requests/assets/5824/h-pc-latest.png`
- `pull_requests/assets/5824/h-ph-latest.png`
- `web_app/src/components/StoryLenses.tsx`
- `web_app/src/components/storyLensesPictures.test.tsx`
- `web_app/src/hooks/useMeetingHighlights.test.ts`
- `web_app/src/hooks/useMeetingHighlights.ts`
- `web_app/src/utils/homeWindow.test.ts`
- `web_app/src/utils/homeWindow.ts`
- `web_docs/docs/development/code-walkthrough.md`
- `web_docs/docs/development/story-pictures.md`

## CI Status

See the PR checks on `6194a1eb5b78`.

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
