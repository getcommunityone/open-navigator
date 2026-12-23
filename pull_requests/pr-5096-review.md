---
pr: 5096
branch: fix/5093-top-story-cards
title: "fix(town): Top stories show meeting or news, the meeting's name, honest outcomes and plainer titles"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: 7a7981d0f95e35fb5e8d1fdb809f719d15b02b39
verdict: approve
---

# PR Review: fix(town): Top stories show meeting or news, the meeting's name, honest outcomes and plainer titles

## Summary

Automated review (#648) for PR #5096 on `fix/5093-top-story-cards`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/place/DiscussionBreakdown.tsx`
- `web_app/src/components/place/StoryCard.css`
- `web_app/src/components/place/StoryCard.tsx`
- `web_app/src/hooks/useMeetingHeadline.ts`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_app/src/pages/town/TownPublicSafety.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_app/src/utils/decisionOutcome.ts`
- `web_app/src/utils/decisionTitleAndOutcome.test.ts`
- `web_app/src/utils/plainDecisionTitle.ts`
- `web_docs/docs/development/your-town-pages.md`

## CI Status

See the PR checks on `7a7981d0f95e`.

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
