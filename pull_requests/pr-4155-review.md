---
pr: 4155
branch: feat/4135-venue-meeting-count
title: "feat(entertainment): show how many meetings name a venue or park on its map card"
author: jcbowyer (opened by cloud worker 2)
reviewed_at: 2026-12-16
reviewer: data-dbt-specialist subagent and coordinator
verdict: approve-with-nits
---

# PR Review: feat(entertainment): show how many meetings name a venue or park on its map card

## Summary

Adds `venue_id` (FK → `public_venue`) and `venue_meeting_count` to `entertainment_location`, matched one to one on
the normalized name within the place's town or county. The API serves `meeting_count` on single points (null when
unmatched), and the street-map card shows "Named in N meetings" with a search link. The match logic, the one-to-one
filter, the contract column order and the escaping were traced and are correct. One reviewer finding (a matched seed
venue could serve `meeting_count: 0`) was fixed in this PR. Verdict: approve-with-nits. It changes a dbt model, so it
is held for the owner's rebuild (`hold: dbt rebuild`).

## Scope of Change

- Files changed: 12 (excluding `web_app/src/lib/api.types.ts`, which is generated)
- Areas touched: dbt_project, api, web_app, web_docs, tests
- Commits: `feat(entertainment): show how many meetings name a venue or park on its map card`, and a follow-up fix
  (`nullif` on a 0 count) together with this review
- Range reviewed: `b620ff960..HEAD`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | read on the head commit before any merge (the first run was cancelled when the auto-review commit landed) |
| Documentation Build | as above |
| Backend Tests | as above |
| API Types | as above |
| PR conventions | success |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data: clean. The count comes from `public_venue.meeting_count`. No match, or 0, is null and shows no line.
  The test places are test-only, as their comment says.
- Personal data: clean. Venues and parks are public places, not people.
- Destructive data changes: none. This adds two columns.

## Strengths

- An unclear match stays null: both sides must be unique before a pair is kept.
- The API keeps working before the rebuild: an `UndefinedColumnError` on the new column falls back to the old query.
- The card escapes every value, and `URLSearchParams` builds the link.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

- Fixed in this PR: `public_venue.meeting_count` is NOT NULL and is 0 for a seed venue that no meeting names, so a
  matched place could serve `meeting_count: 0`. Verified in `public_venue.sql` (`coalesce(f.meeting_count, 0)` for
  seed rows). The mart now stores `nullif(meeting_count, 0)`; the schema and docs say so.

### 🔵 Nits / suggestions (Minor)

- `entertainment_location.sql`: `placed` repeats the county and place joins of the final select. The cost is small,
  and a shared CTE could carry both.
- `api/routes/entertainment_locations.py`: an `UndefinedColumnError` on some other column during the fallback is
  reported as "not published". This is the same behaviour as before.
- The card's link is a text search for the place's name in its state, not a list of the exact meetings. A
  meetings-by-venue route would be sharper once #3362 serves venues.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `feat/4135-…`, `Refs #4135` (the matched-place count goes in the docs after the rebuild) |
| Conventional Commits | ✅ | Co-author trailer present |
| No fabricated data | ✅ | Null, never 0 |
| New Python in `packages/` | n/a | |
| dbt for transformations | ✅ | The match is in dbt; the API only reads |
| Naming | ✅ | `state_code` and `state` unchanged; no dim/fact |
| Keys | ✅ | FK constraint plus `relationships` and `unique` tests on `venue_id` |
| Docs | ✅ | `entertainment-locations-layer.md` |
| Telemetry | ✅ | Existing span covers the route |
| Tests | ✅ | API tests (13), vitest (7), tsc, `dbt parse`, ODCS check |

## Test Coverage

Run locally: `pytest tests/test_api_entertainment_locations_3978.py tests/test_api_entertainment_venue_match_4135.py`
(13 passed), `npx vitest run src/components/stance/venueLayer.test.tsx` (7 passed), `npx tsc --noEmit` (clean),
`dbt parse` (ok), `python -m models.odcs --check` (current). `dbt ls --select entertainment_location+` and a build
were not run because the warehouse isn't reachable from the cloud session. The match count needs the owner's rebuild.

## Verdict

approve-with-nits. Held for `dbt rebuild`: the owner merges after rebuilding `public_venue` and
`entertainment_location`.
