---
pr: 1943
branch: feat/1938-share-link-detail
title: "feat(stories): share links carry the screen's headline, a description and the exact screen (#1938)"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: ca2795b7c8dfc20ce51dbe07ad19a797588af463
verdict: approve
---

# PR Review: feat(stories): share links carry the screen's headline, a description and the exact screen (#1938)

## Summary

Automated review (#648) for PR #1943 on `feat/1938-share-link-detail`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/ScopeBar.tsx`
- `web_app/src/components/stance/StoryShare.tsx`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/storyShareCopy.test.ts`
- `web_app/src/utils/storyShareCopy.ts`
- `web_app/src/utils/useDocumentTitle.ts`

## CI Status

See the PR checks on `ca2795b7c8df`.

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
