---
pr: 1906
branch: fix/1715-topic-county-card
title: "fix(stories): a topic story's county card stays up while the mouse moves to its button"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: cd654875d76b18497a94dcc98e5cf54f1efde7c5
verdict: approve
---

# PR Review: fix(stories): a topic story's county card stays up while the mouse moves to its button

## Summary

Automated review (#648) for PR #1906 on `fix/1715-topic-county-card`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/topic-county-card.check.mjs`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/mapCardHold.test.ts`
- `web_app/src/components/stance/mapCardHold.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `cd654875d76b`.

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
