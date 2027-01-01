---
pr: 6057
branch: perf/6054-my-block-first
title: "perf(web_app,api): My block opens first when signed in, and doesn't wait for the officials list (#6054)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: 6668f256adc798dbb6074cab08c6111b88eecf7a
verdict: approve
---

# PR Review: perf(web_app,api): My block opens first when signed in, and doesn't wait for the officials list (#6054)

## Summary

Automated review (#648) for PR #6057 on `perf/6054-my-block-first`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/near_home.py`
- `packages/core-lib/src/core_lib/privacy/names.py`
- `packages/core-lib/src/core_lib/privacy/served.py`
- `packages/core-lib/tests/test_officials_index_6054.py`
- `tests/test_api_near_home_4216.py`
- `web_app/src/components/NeighborhoodFollow.test.tsx`
- `web_app/src/components/feed/BlockFeed.test.tsx`
- `web_app/src/components/feed/BlockFeed.tsx`
- `web_app/src/components/feed/Feed.test.tsx`
- `web_app/src/components/feed/Feed.tsx`
- `web_app/src/lib/myNeighborhood.ts`
- `web_app/src/pages/HomeV9.tsx`
- `web_app/src/utils/feed.test.ts`
- `web_app/src/utils/feed.ts`
- `web_docs/docs/development/home-decisions-first.md`

## CI Status

See the PR checks on `6668f256adc7`.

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
