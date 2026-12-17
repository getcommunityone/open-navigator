---
pr: 4230
branch: feat/4204-your-town-pages
title: "feat(places): Your town gets a front page and tabs that are separate pages"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 0769df3b4ae3e0977aa60e7d8fb1f4a0bc6b1c69
verdict: approve
---

# PR Review: feat(places): Your town gets a front page and tabs that are separate pages

## Summary

Automated review (#648) for PR #4230 on `feat/4204-your-town-pages`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/place_scope.py`
- `api/routes/lenses.py`
- `api/routes/meeting_browse.py`
- `api/routes/money_flow.py`
- `api/routes/places.py`
- `tests/test_api_places_4204.py`
- `web_app/src/App.tsx`
- `web_app/src/api/meetings.ts`
- `web_app/src/api/officialContacts.ts`
- `web_app/src/api/places.ts`
- `web_app/src/components/FollowTheMoney.tsx`
- `web_app/src/components/MoneyGameModal.tsx`
- `web_app/src/components/actions/GiveLine.tsx`
- `web_app/src/components/actions/OfficialActions.tsx`
- `web_app/src/components/place/MeetingHighlights.tsx`
- `web_app/src/components/place/TownFollow.tsx`
- `web_app/src/data/seo/routes.json`
- `web_app/src/hooks/useMeetingHighlights.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/HomeV9.tsx`
- `web_app/src/pages/MeetingDocuments.tsx`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_app/src/pages/town/TownLayout.tsx`
- `web_app/src/pages/town/TownSections.tsx`
- `web_app/src/pages/town/YourTown.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_app/src/utils/townFront.ts`
- `web_app/src/utils/townPaths.ts`
- `web_docs/docs/data-sources/homeless-resources.md`
- `web_docs/docs/data-sources/wikimedia-place-photos.md`
- `web_docs/docs/development/favorite-places.md`
- `web_docs/docs/development/follows-and-subscriptions.md`
- `web_docs/docs/development/governing-bodies.md`
- `web_docs/docs/development/site-look-and-navigation.md`
- `web_docs/docs/development/weekly-edition-design.md`
- `web_docs/docs/development/your-town-pages.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `0769df3b4ae3`.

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
