---
pr: 4136
branch: feat/3978-venues-data-and-map
title: "feat(entertainment): load venues and parks and draw every locations layer on the shape map"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: read-only reviewer subagent and coordinator
head_sha: 248177054b2b18578c961b170eb6b2b7c64d34f2
verdict: approve-with-nits
---

# PR Review: load venues and parks and draw every locations layer on the shape map

## Summary

Loads OpenStreetMap music venues, arenas, stadiums and parks, builds `entertainment_location`, adds the per-state counts
route, and draws venues, crashes, health centers and cameras on the same state and county shapes as the data center
sites. One real risk was found in review (a one-state load would have emptied the map everywhere else) and fixed on the
branch. Nothing blocking remains.

## Scope of Change

- Files changed: 42 (+1462 / -407, excluding generated types and this file)
- Areas touched: packages/ingestion, dbt_project, api, web_app, web_docs
- Range reviewed: `26754bb48..248177054`

## CI Status

Documentation Build, CodeQL and PR conventions passed on the first push. The required checks run again on the final
commit and must be green before merge.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean.
- **Fabricated data:** clean. Every count comes from the API; a missing table gives an explicit unavailable message.
- **Personal data:** clean. Crash marks carry no name, and the "We don't show who was in a crash" wording is kept.
- **Destructive or bulky data changes:** clean. No raw file is committed.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

- **Fixed.** `entertainment_locations.py` with `stg_osm__entertainment_location.sql`: staging keeps only the newest load, so
  `--state AL --write` would have dropped every other state from the map. The loader now refuses the pair, with a test.

### 🔵 Nits / suggestions (Minor)

- `api/routes/entertainment_locations.py`: `/location-states` isn't cached on the server, unlike `/locations`. The browser
  keeps it for 30 minutes.
- `pointLayers.ts`, `usePointGroups`: resizing the window across a zoom step shows the loading line for a moment.
- Two messages for a missing table: "not available yet" on the shapes, "not loaded yet" on the street map.

Considered and not changed: on the home map the frame's title stays the meeting count (#2592), as it does for the data
center sites, and the layer's own count sits beside the switch with its ⓘ.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Closes #3978; follow-up #4135 |
| Conventional Commits | yes | |
| No fabricated data | yes | |
| New Python in `packages/` | yes | `python -m ingestion.osm.layercake` |
| dbt for transformations | yes | County and town match is in the mart |
| Keys | yes | Primary key and two foreign keys declared |
| Scope label matches filter | yes | The count line, marks and route use the same state |
| Docs | yes | Layer page, crash and camera notes, citations |
| Tests | yes | Loader, routes, shared drawing, each layer |

## Test Coverage

Run locally: map tests 1,118 passed; OpenStreetMap and venue API tests passed, with the new loader test; `tsc`, web build
and docs build passed; dbt build 31 of 31. Ruff: one B008 on an existing `Query` default, the pattern used across
`api/routes`. Maps checked by eye on real data, desktop and phone.

## Verdict

approve-with-nits. Merge when the required checks are green on the final commit.
