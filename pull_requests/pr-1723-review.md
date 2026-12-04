---
pr: 1723
branch: fix/1702-phone-deep-link-lands
title: "fix(stories): a link to a story screen opens that screen and keeps its address on a phone"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: f74db3b121af3607cf328c1252eba19a13956d80
verdict: approve
---

# PR Review: fix(stories): a link to a story screen opens that screen and keeps its address on a phone

## Summary

Automated review (#648) for PR #1723 on `fix/1702-phone-deep-link-lands`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/story-deep-link.check.mjs`
- `web_app/src/components/stance/useStoryScreens.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `f74db3b121af`.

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
