---
pr: 1534
branch: fix/1533-national-map-dot-reveal
title: "fix(home): reveal the national map dots in place"
author: jcbowyer
reviewed_at: 2026-11-29
reviewer: github-actions
head_sha: c3b7893041ca202b24e4a85d1bb60b88c25f5e07
verdict: approve
---

# PR Review: fix(home): reveal the national map dots in place

## Summary

Automated review (#648) for PR #1534 on `fix/1533-national-map-dot-reveal`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/hero-topic-switch.check.mjs`
- `web_app/src/components/HeaderPlaceScope.tsx`
- `web_app/src/components/home/HomeCandidateTopicCard.tsx`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/stance/BoxFlightProvider.tsx`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `c3b7893041ca`.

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
