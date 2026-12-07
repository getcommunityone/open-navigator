---
pr: 2401
branch: fix/2400-drill-state-colours
title: "fix(maps): colour a drilled data-centers state from the national speaker counts"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: a5b437bb02ca7d935eaa5d289df3736a3f177dfc
verdict: approve
---

# PR Review: fix(maps): colour a drilled data-centers state from the national speaker counts

## Summary

Automated review (#648) for PR #2401 on `fix/2400-drill-state-colours`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_centers.py`
- `tests/test_api_data_center_positions.py`
- `web_app/src/api/dataCenters.ts`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/components/stance/mapLayer.ts`
- `web_app/src/components/stance/positionPlaces.test.tsx`
- `web_app/src/components/stance/positionPlaces.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `a5b437bb02ca`.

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
