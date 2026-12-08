---
pr: 2629
branch: fix/2610-tile-quotes
title: "fix(home): moving across a state's tiles moves through its quotes"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 9b563eb052ae7dcca21f64f4a7f74b4e88d485b6
verdict: approve
---

# PR Review: fix(home): moving across a state's tiles moves through its quotes

## Summary

Automated review (#648) for PR #2629 on `fix/2610-tile-quotes`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/assets/2610/after-TX.png`
- `pull_requests/assets/2610/before-TX.png`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/quoteForTile.test.ts`
- `web_app/src/components/home/quoteForTile.ts`
- `web_app/src/utils/mapQuote.test.ts`
- `web_app/src/utils/mapQuote.ts`
- `web_docs/docs/guides/data-stories-changes/2026-12-08-2610-tiles-walk-quotes.md`

## CI Status

See the PR checks on `9b563eb052ae`.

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
