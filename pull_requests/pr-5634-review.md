---
pr: 5634
branch: feat/5623-officials-together
title: "feat(reels): Officials shows who spoke on the same decisions (#5623)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: 07e0511e77380fc95a4970f3b6c2a7a5b264b1ab
verdict: approve
---

# PR Review: feat(reels): Officials shows who spoke on the same decisions (#5623)

## Summary

Automated review (#648) for PR #5634 on `feat/5623-officials-together`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/reel_map_rules.py`
- `api/reel_officials.py`
- `api/routes/reel_map.py`
- `pull_requests/assets/5634/one-bainbridge-desk.png`
- `pull_requests/assets/5634/several-federalway-desk.png`
- `pull_requests/assets/5634/several-federalway-person-desk.png`
- `pull_requests/assets/5634/several-federalway-phone.png`
- `tests/test_api_reel_map_5525.py`
- `tests/test_reel_officials_5623.py`
- `web_app/src/components/reels/map/OfficialWeb.tsx`
- `web_app/src/components/reels/map/OfficialsTab.tsx`
- `web_app/src/components/reels/map/TopicMap.tsx`
- `web_app/src/components/reels/map/mapColors.ts`
- `web_app/src/components/reels/map/officials.test.tsx`
- `web_app/src/components/reels/map/topicMap.test.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/utils/officialWeb.test.ts`
- `web_app/src/utils/officialWeb.ts`
- `web_app/src/utils/reelMap.test.ts`
- `web_app/src/utils/reelMap.ts`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `07e0511e7738`.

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
