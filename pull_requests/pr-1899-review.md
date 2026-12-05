---
pr: 1899
branch: fix/1696-one-name-per-record
title: "fix(stories): one name per record in the story and on /data-centers, and each screen links to its section keeping the place"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 925316aad94211472e945ca57be5004ed9bc8063
verdict: approve
---

# PR Review: fix(stories): one name per record in the story and on /data-centers, and each screen links to its section keeping the place

## Summary

Automated review (#648) for PR #1899 on `fix/1696-one-name-per-record`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/story-flow.check.mjs`
- `web_app/src/components/stance/StoryScreenFrame.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/pages/DataCenters.tsx`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/utils/dataStory.ts`
- `web_app/src/utils/recordNames.test.ts`
- `web_app/src/utils/recordNames.ts`
- `web_docs/docs/development/site-usability-refactor-design.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `925316aad942`.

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
