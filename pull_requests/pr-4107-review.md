---
pr: 4107
branch: feat/3978-venues-layer
title: "feat(map): music venues and parks as a locations layer on the Entertainment map"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: subagent (frontend-specialist, read-only) and coordinator (cloud worker 1)
verdict: approve
---

# PR Review: feat(map): music venues and parks as a locations layer on the Entertainment map

## Summary
Adds the "Venues and parks" locations layer (`?layer=venues`) to the Entertainment map, mirroring the deadly crashes
layer: a Show switch option, a server-clustered Leaflet map over `GET /api/entertainment/locations`, round dark marks
for venues and square amber marks for parks (merged per kind), a card with name, kind, town and OSM link, and a
`ChartFrame` with a plain title, the coverage note, a key that matches the marks and the ODbL credit. The reviewer
found every crash wiring site has a venue counterpart with the right precedence, the popup is escaped, hooks are
ordered correctly and the state-bounds logic can't hang. Two nits are fixed here. Verdict: approve.

## Scope of Change
- Files changed: 18 (+ this review); areas: web_app, web_docs
- Commits: 09cd84f6a feat(map): music venues and parks as a locations layer on the Entertainment map; a7089c89a docs(pr-4107): auto-write rubric review (replaced by this file); this commit (review nits, review file)
- Range reviewed: `880c64463..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | running at review time; local `npx vitest run` 3224 passed, `tsc --noEmit` clean |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. No count is claimed in the title; an unavailable or empty answer shows an explicit overlay; no meeting count is shown (not served yet).
- Personal data: clean. Places only (OSM features); no people.
- Destructive data changes: none.

## Strengths
- One switch for every locations layer; Comments stays the default; `ownLayer` drops the layer on any other topic.
- The atlas loader is shared (`stateAtlas.ts`), same query key, so the state bounds cost no extra request.
- Colours are not a side (tested against the stance green and `BOX_COLORS`).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Fixed here: `VenueLayerFrame.tsx` now keys the map by state, so a new place never shows the last place's overlay or dots while it loads.
- Fixed here: `VenueClusterMap.tsx` tooltip count uses `toLocaleString`, like the title.
- `VenueLayerFrame.tsx` VENUE_KEY always lists the grouped rows; at street level groups appear only for places at one spot. Kept: the key stays stable as the reader zooms.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `feat/3978-...`, `Refs #3978` (loader run, mart and meeting count remain) |
| Conventional Commits | Pass | co-author trailer present |
| No fabricated data | Pass | see scans |
| Every map has a takeaway title and legend | Pass | `ChartFrame` with title and key from the drawing constants; plain title while no count is served |
| UX: simple first | Pass | one layer at a time, dots only when picked, choice carried in `?layer=` |
| Docs | Pass | `entertainment-locations-layer.md`, "Map layer (third slice)" |
| Tests | Pass | `venueLayer.test.tsx` |
| dbt, Naming, Keys, Calendar years, New Python | n/a | not touched |

## Test Coverage
Entertainment-only ownership, Comments default, switch wording, the two marks and their key, popup escaping and
missing values, frame title and credit. Not covered: Leaflet drawing (no browser in vitest; mocked as in the crashes
test).

## Verdict
approve
