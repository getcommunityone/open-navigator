---
pr: 4350
branch: feat/4340-no-street-address
title: "feat(web_app): stop asking for a street address on every page"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: f318d678ffba6a6f18660dc53d9fb9d244d31d46
verdict: approve
---

# PR Review: feat(web_app): stop asking for a street address on every page

## Summary

Automated review (#648) for PR #4350 on `feat/4340-no-street-address`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/governing_body.py`
- `api/routes/near_home.py`
- `tests/test_api_governing_body_244.py`
- `tests/test_api_governing_body_officials_245.py`
- `tests/test_api_near_home_4216.py`
- `tests/test_governing_body_live_244.py`
- `tests/test_response_cache_allowlist_3540.py`
- `web_app/src/App.tsx`
- `web_app/src/components/CensusDrilldownLocalView.tsx`
- `web_app/src/components/HomeMoneyAndSnapshot.tsx`
- `web_app/src/components/MapPlaceSearch.test.ts`
- `web_app/src/components/MapPlaceSearch.tsx`
- `web_app/src/components/PinnedAddressParcelCard.tsx`
- `web_app/src/components/PinnedPlaceCard.tsx`
- `web_app/src/components/search/SearchStart.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/CensusDrilldownMapPage.tsx`
- `web_app/src/pages/NearHomePage.test.tsx`
- `web_app/src/pages/NearHomePage.tsx`
- `web_app/src/pages/WhoGovernsPage.test.tsx`
- `web_app/src/pages/WhoGovernsPage.tsx`
- `web_app/src/pages/reachable.test.tsx`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_app/src/pages/town/TownSections.tsx`
- `web_app/src/utils/devicePoint.ts`
- `web_app/src/utils/governingBody.test.ts`
- `web_app/src/utils/governingBody.ts`
- `web_app/src/utils/nearHome.ts`
- `web_docs/docs/development/favorite-places.md`
- `web_docs/docs/development/governing-bodies.md`
- `web_docs/docs/development/privacy-and-data-ethics.md`
- `web_docs/docs/development/site-map.md`
- `web_docs/docs/guides/site-navigation.md`
- `web_docs/docs/legal/privacy-policy.md`

## CI Status

See the PR checks on `f318d678ffba`.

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
