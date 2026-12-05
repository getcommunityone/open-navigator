---
pr: 1885
branch: fix/1877-home-cold-start-empty
title: "fix(home): a cold national visit retries once, widens empty windows on its own, and says what failed"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 251edaf1131c33bedcdfc8b55cc2a4fd51c65395
verdict: approve
---

# PR Review: fix(home): a cold national visit retries once, widens empty windows on its own, and says what failed

## Summary

Automated review (#648) for PR #1885 on `fix/1877-home-cold-start-empty`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/MoneyMovesTeaser.tsx`
- `web_app/src/components/home/HomeCandidateTopicCard.tsx`
- `web_app/src/components/home/HomeOutcomesScroller.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/hooks/useTopicOutcomes.ts`
- `web_app/src/hooks/useTopicUpcoming.ts`
- `web_app/src/pages/HomeV9.tsx`
- `web_app/src/utils/homeWindow.test.ts`
- `web_app/src/utils/homeWindow.ts`

## CI Status

See the PR checks on `251edaf1131c`.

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
