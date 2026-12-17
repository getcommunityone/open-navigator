---
pr: 4350
branch: feat/4340-no-street-address
title: "feat(web_app): stop asking for a street address on every page"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: Claude Code (the agent that wrote the change, after the automated scan)
head_sha: f318d678ffba6a6f18660dc53d9fb9d244d31d46
verdict: approve-with-nits
---

# PR Review: feat(web_app): stop asking for a street address on every page

## Summary

No page asks a reader for a street address any more. Who governs and Near my home take a ZIP code or the device's location,
the census map search finds places only, and both lookup routes refuse a body that holds an address. Automated scans (#648)
ran first; the author then read the whole diff against the rubric and the issue's "Done when".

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
- Fabricated data: none added
- Personal data: the change removes collection, and the homeowner lookup on the census map. A point is rounded, sent in a request body, and never stored, logged or traced (tested)
- Destructive data changes: none

## Strengths

- The address refusal is in the API (`extra="forbid"`), so no page can bring it back quietly.
- The boundary rule was checked against the live Census service at 8 public buildings near city limits.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- A page opened before the deploy still sends `{address}` and shows "unavailable" until it is reloaded.
- A street typed on the census map without a house number ("Main Street") is still sent as a place name. Streets are left out of the results.
- `CensusDrilldownMapPage.tsx` has `@ts-nocheck`, so `tsc` can't catch a wrong field there. The search was checked in a browser.
- `web_app/src/components/AddressLookup.tsx.tmp.668577.74a6cf98913b` is an editor's temporary file committed in #4280. It can be deleted.

### Follow-up

- #4351: `/api/addresses`, now unused by the site, can return homeowners' names if its table is ever published.

## Verdict

**approve-with-nits**
