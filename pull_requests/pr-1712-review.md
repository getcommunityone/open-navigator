---
pr: 1712
branch: fix/1706-county-hover-card-in-view
title: "fix(stories): the county hover card is drawn in view, and a click keeps it open"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: 8545fa2bacb398c117c7d8bcec9f668e636e791e
verdict: approve
---

# PR Review: fix(stories): the county hover card is drawn in view, and a click keeps it open

## Summary

Automated review (#648) for PR #1712 on `fix/1706-county-hover-card-in-view`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/QuoteCard.css`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/countyCardCorner.test.tsx`
- `web_app/src/components/stance/countyCardCorner.ts`
- `web_app/src/styles/stance.css`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `8545fa2bacb3`.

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
