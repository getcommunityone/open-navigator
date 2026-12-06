---
pr: 2096
branch: fix/2094-state-rank-per-capita
title: "fix(stories): headlines rank states by meetings per 100,000 residents, not by raw counts"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 9204f32fad119e6aa90ede821dd4e9319f9e373e
verdict: approve
---

# PR Review: fix(stories): headlines rank states by meetings per 100,000 residents, not by raw counts

## Summary

Automated review (#648) for PR #2096 on `fix/2094-state-rank-per-capita`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/utils/storyCaption.test.ts`
- `web_app/src/utils/storyCaption.ts`
- `web_app/src/utils/storyCaptionPosition.test.ts`
- `web_docs/docs/development/story-captions.md`

## CI Status

See the PR checks on `9204f32fad11`.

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
