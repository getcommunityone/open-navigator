---
pr: 1739
branch: feat/1691-hover-card-counts
title: "feat(stories): the map's hover card shows the state's counts beside the quote"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: 9a12bd34b250ab0ac18bb8c52130d1f2064ecc82
verdict: approve
---

# PR Review: feat(stories): the map's hover card shows the state's counts beside the quote

## Summary

Automated review (#648) for PR #1739 on `feat/1691-hover-card-counts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/hover-counts.check.mjs`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/stateCountsLine.test.ts`
- `web_app/src/components/home/stateCountsLine.ts`
- `web_app/src/components/stance/QuoteCard.css`
- `web_app/src/components/stance/QuoteCard.test.tsx`
- `web_app/src/components/stance/QuoteCard.tsx`
- `web_app/src/components/stance/StoryDotMap.tsx`
- `web_app/src/styles/stance.css`
- `web_docs/docs/development/site-usability-refactor-design.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `9a12bd34b250`.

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
