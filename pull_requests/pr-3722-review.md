---
pr: 3722
branch: feat/2895-favorite-cities
title: "feat(account): save up to 10 favorite places and switch to one in a click"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: api-specialist subagent and coordinator (cloud worker 1)
verdict: approve-with-nits
---

# PR Review: feat(account): save up to 10 favorite places and switch to one in a click

## Summary
Adds `GET/POST/DELETE /api/me/places` on `user_locations`, a Save button on the place page and in the header's place
picker, and "Your saved places" listed first in that picker, as the #2895 contract asks. The `{state_code, city}` form
of POST is recorded on the issue as a dated contract line. The reviewer subagent found a 500 when the place is already
followed at another level, a 500 on a double click, and the display name stored where the plain name belongs (so the
header never showed "Saved" for some places). All three are fixed in bab6a30, with tests. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 16 before this review file (+911 / -6; api.types.ts excluded, it is regenerated)
- Areas touched: api, web_app, web_docs, tests
- Commits:
  - 5345705 feat(account): save up to 10 favorite places and switch to one in a click
  - bab6a30 fix(account): favorites reuse a place's feed row, survive a double click, store the plain name
- Range reviewed: `origin/main..bab6a30`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | Running when this review was written; the merge waits for them |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Nothing is shown before the server answers; signed out there is no stand-in list.
- Personal data: clean. Only a jurisdiction id is stored, with its name and state taken from `public.jurisdictions`, never typed coordinates. Logs and spans hold counts only. Account deletion removes the rows.
- Destructive data changes: clean.

## Strengths
- The contract is followed closely (status codes, limit message, oldest first, no-store), and `/api/me/places` is on the cache never-list.
- Tests cover every Done-when API case, including another user's places being unreachable and account deletion.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
Fixed in bab6a30:
- `favorite_places.py`: saving a place the reader followed at another level hit the unique index and returned 500. That row now becomes the favorite (test added).
- `favorite_places.py`: a double click raced to an IntegrityError and a 500. It now answers 200.
- `favorite_places.py`: `name` was `coalesce(display_name, name)`, so `findFavorite` and `favoriteToLocation` (which compare against and send the header's city name) broke for places with a display name. It's now `jurisdictions.name` (test added).
- `favorite_places.py`: an unknown place at the limit answered 422; it now answers 404 (test added).
### 🔵 Nits / suggestions (Minor)
- The limit is checked before the insert and not under a lock, so two different saves sent at the same moment at 9 places could both land. This is documented.
- On an existing database the unique index isn't created by `create_all`. The API's duplicate check covers it, and the doc gives the index for the owner to add.
- Removing a favorite that was the feed's primary location doesn't promote another row to primary.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/2895-…`, `Closes #2895`; the contract addition is a dated comment |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| Scope label matches filter | ✅ | A favorite pick goes through `usePlacePick`, same as a geocoder pick |
| Privacy (users' data) | ✅ | Jurisdiction only; deleted with the account |
| Telemetry and logging | ✅ | OTel spans per route, loguru without identities |
| Docs | ✅ | `web_docs/docs/development/favorite-places.md` |
| Tests | ✅ | |

## Test Coverage
`tests/test_favorite_places_routes.py` (13 tests) passes, as do the feed, oauth/contact, cache-allowlist and
email-prefs tests. `SaveFavoritePlaceButton.test.tsx` passes with the Follow and needsAuth tests (59). `tsc --noEmit` is
clean. Not checked in a browser with a signed-in account: there are no OAuth credentials in this cloud session.

## Verdict
approve-with-nits. Merge once the required CI is green.
