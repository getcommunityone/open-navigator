---
pr: 5251
branch: feat/5250-national-page-tiles
title: "feat(web): National page opens with the map, then one simple tile per topic"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 182d781750e73ecf876b6e0ea0ea935ef1f7575b
verdict: approve
---

# PR Review: feat(web): National page opens with the map, then one simple tile per topic

## Summary

Automated review (#648) for PR #5251 on `feat/5250-national-page-tiles`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.gitattributes`
- `api/main.py`
- `api/routes/homeless_resources.py`
- `pull_requests/assets/new-layout/5250/national.png`
- `pull_requests/assets/new-layout/5250/one-town.png`
- `tests/test_api_shelter_points.py`
- `tests/test_response_cache_allowlist_3540.py`
- `web_app/src/api/shelters.ts`
- `web_app/src/components/TopicThingCount.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/DataStories.test.tsx`
- `web_app/src/pages/DataStories.tsx`
- `web_app/src/styles/stance.css`
- `web_app/src/utils/storyIndex.test.ts`
- `web_app/src/utils/storyIndex.ts`
- `web_app/src/utils/topicThings.test.tsx`
- `web_app/src/utils/topicThings.ts`
- `web_docs/docs/development/national-page-tiles.md`
- `web_docs/docs/development/site-map.md`

## CI Status

See the PR checks on `182d781750e7`.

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
