---
pr: 5641
branch: fix/5638-map-steps-to-streets
title: "fix(maps): pins maps come closer step by step, streets last, and the list follows the area"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 52e7b2c05c365e572384f0cd60edf31d0c49b2df
verdict: approve-with-nits
---

# PR 5641 review

## Summary
The places maps under Maps are one drawing that a camera moves over: country, state, closer on plain county shapes, and the
street map with building shapes only as the last step. The list beside the map shows the open state's own places or its
counties instead of every state. One small read-only route gives the county counts.

![Computer](https://github.com/getcommunityone/open-navigator/blob/a45883861a30e23c72de573bd802e3462c00343d/pull_requests/assets/5641/steps-computer.png?raw=true)
![Phone](https://github.com/getcommunityone/open-navigator/blob/a45883861a30e23c72de573bd802e3462c00343d/pull_requests/assets/5641/steps-phone.png?raw=true)

## Scope of Change
- Web: `PlacesMapView` split into the page wiring, `PlacesPinsMap` (the drawing), `placesZoom` (the step rules) and
  `SiteList`. Small additions to files other maps share: `useFlyingFrame` (a per-frame callback, frames to a thousandth of a
  unit), `usePointGroups` (an optional box), `SiteMarks` / `PointMarks` (a transform origin), `PointStreet` (its Back button is
  now optional), `albersLonLat`.
- API: `GET /api/places-map/counties`, in both `api/app.py` and `api/main.py`, with regenerated types.
- Docs: `guides/data-explorer-matrix-map.md`.

## CI Status
Read on the PR's Checks tab; merged only with every required check green.

## Findings
### 🔴 Blocking
None.

### 🟡 Important
None open. Found and fixed while reviewing: pins outside the view stayed in the page, so a keyboard could land on one nobody
could see. Only pins in view are drawn now.

### 🔵 Nits
- The steps are not in the page's address, so a link opens the whole state. This was a choice; the browser's Back leaves the state.
- Health centers and hospitals have no county on record, so an open state has no list beside that map.
- 1,881 of the data center sites have an approximate location. The street step says so for each one.

## Neutrality and privacy
Counts of mapped places only; no ranking claim is made in a title. The shelter layer keeps its privacy note and its source
already leaves out domestic violence shelters. No person's data is read or shown. Nothing about the reader is stored.

## Verification
- 149 web tests in the 19 files that touch the changed code, and 8 API tests, pass. `tsc --noEmit` exits 0.
- In a browser at 1440 and 390 wide: the slide drew about 42 frames each way with no page or API errors, and the first street
  tile appeared only at the last step.
- Alabama's county counts add up to the map's title for cameras (3,166), crashes (4,436) and venues (1,877).
