---
pr: 2324
branch: feat/2323-ga4-conversions
title: "feat(analytics): GA4 events for conversions, honour Do Not Track, no hits from localhost"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 8e9debc05d81b57d97140c77b9d646456092014b
verdict: approve
---

# PR Review: feat(analytics): GA4 events for conversions, honour Do Not Track, no hits from localhost

## Summary

Automated review (#648) for PR #2324 on `feat/2323-ga4-conversions`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/pr-2324-review.md`
- `web_app/index.html`
- `web_app/src/components/home/HomeCandidateTopicCard.tsx`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/stance/MapDrillBar.tsx`
- `web_app/src/components/stance/NextStepsPanel.tsx`
- `web_app/src/components/stance/StoryShare.tsx`
- `web_app/src/hooks/useMapDrill.ts`
- `web_app/src/lib/analytics.test.ts`
- `web_app/src/lib/analytics.ts`
- `web_app/src/main.tsx`
- `web_docs/docs/development/analytics-events.md`
- `web_docs/docs/legal/privacy-policy.md`

## CI Status

See the PR checks on `8e9debc05d81`.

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
