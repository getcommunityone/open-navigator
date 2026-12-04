---
pr: 1735
branch: feat/1675-speaker-card
title: "feat(stories): speaker quotes show the role and the position as labelled chips, on one card"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: 512c50e80b9c7ae60ec8f5892fed80f60e076e72
verdict: approve
---

# PR Review: feat(stories): speaker quotes show the role and the position as labelled chips, on one card

## Summary

Automated review (#648) for PR #1735 on `feat/1675-speaker-card`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/PositionsBlock.tsx`
- `web_app/src/components/stance/PositionsSummary.tsx`
- `web_app/src/components/stance/QuoteCard.css`
- `web_app/src/components/stance/QuoteCard.test.tsx`
- `web_app/src/components/stance/QuoteCard.tsx`
- `web_app/src/components/stance/SidesBlock.tsx`
- `web_app/src/components/stance/VoicesGroups.test.tsx`
- `web_app/src/components/stance/VoicesGroups.tsx`
- `web_app/src/components/stance/quoteCardUtils.ts`
- `web_app/src/styles/stance.css`
- `web_app/src/utils/speakerRole.test.ts`
- `web_app/src/utils/speakerRole.ts`
- `web_docs/docs/development/site-usability-refactor-design.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `512c50e80b9c`.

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
