---
pr: 1919
branch: feat/1693-map-coverage-vs-quiet
title: "feat(stories): the maps tell places we don't record from places where the topic never came up"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 8ee4ce38b707081cfe6b74dcd81acd36ef8582e2
verdict: approve
---

# PR Review: feat(stories): the maps tell places we don't record from places where the topic never came up

## Summary

Automated review (#648) for PR #1919 on `feat/1693-map-coverage-vs-quiet`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/recorded_coverage.py`
- `tests/test_api_data_center_sites_timeline.py`
- `web_app/src/api/sitesTimeline.ts`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/stance/MapBox.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryDotMap.tsx`
- `web_app/src/components/stance/countyMapWords.test.ts`
- `web_app/src/components/stance/countyMapWords.ts`
- `web_app/src/hooks/useStateCoverage.ts`
- `web_app/src/utils/coverageCase.test.ts`
- `web_app/src/utils/coverageCase.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `8ee4ce38b707`.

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
