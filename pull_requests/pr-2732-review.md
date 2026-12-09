---
pr: 2732
branch: fix/2719-drill-sets-page-place
title: "fix(home): drilling into a state makes it the page's place: header, search and headline follow"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: d3732c565a863d6f718ddeb58508cea71445e462
verdict: approve
---

# PR Review: fix(home): drilling into a state makes it the page's place: header, search and headline follow

## Summary

Automated review (#648) for PR #2732 on `fix/2719-drill-sets-page-place`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/assets/2719/after-data-centers-1-national.png`
- `pull_requests/assets/2719/after-data-centers-2-drilled.png`
- `pull_requests/assets/2719/after-data-centers-3-back.png`
- `pull_requests/assets/2719/after-traffic-safety-1-national.png`
- `pull_requests/assets/2719/after-traffic-safety-2-drilled.png`
- `pull_requests/assets/2719/after-traffic-safety-3-back.png`
- `pull_requests/assets/2719/before-data-centers-1-national.png`
- `pull_requests/assets/2719/before-data-centers-2-drilled.png`
- `pull_requests/assets/2719/before-data-centers-3-back.png`
- `pull_requests/assets/2719/before-traffic-safety-1-national.png`
- `pull_requests/assets/2719/before-traffic-safety-2-drilled.png`
- `pull_requests/assets/2719/before-traffic-safety-3-back.png`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/home/HomeCandidateTopicCard.tsx`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/pages/HomeV9.tsx`
- `web_app/src/utils/drillSetsPlace.test.ts`
- `web_app/src/utils/headerPlace.ts`
- `web_docs/docs/development/site-look-and-navigation.md`

## CI Status

See the PR checks on `d3732c565a86`.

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
