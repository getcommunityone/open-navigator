---
pr: 4564
branch: fix/4562-saved-town-place-button
title: "fix(web_app): the place button names the saved town and switches to it in one click (#4562)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 134461ce31e57931ee95af44be57ff46ae826ca3
verdict: approve
---

# PR Review: fix(web_app): the place button names the saved town and switches to it in one click (#4562)

## Summary

Automated review (#648) for PR #4564 on `fix/4562-saved-town-place-button`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/PlaceControl.test.tsx`
- `web_app/src/components/stance/PlaceControl.tsx`
- `web_app/src/components/stance/StoryShortcuts.test.tsx`
- `web_app/src/contexts/LocationContext.tsx`
- `web_app/src/hooks/useStoryScope.test.tsx`
- `web_app/src/pages/Nonprofits.test.tsx`
- `web_app/src/pages/TopicStory.test.tsx`
- `web_app/src/pages/TopicStoryStatus.test.tsx`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `134461ce31e5`.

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
