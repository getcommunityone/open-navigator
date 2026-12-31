---
pr: 5868
issue: 5847
branch: feat/5847-parks-bikes-parking
title: "feat(maps): parks, bike paths, parking and what is around a reader"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: 9c241695269825bee0aabc9e0dbc6b616af2b23a
verdict: approve-with-nits
---

# PR 5868: parks, bike paths, parking and what our maps hold around a reader

## Summary
Loads parks, bike paths, parking, bus stops and car chargers from Overture Maps and OpenStreetMap, and builds two tables that count them, and the things already on our maps, by neighborhood, tract, ZIP and town. `POST /api/my-block` reads both. The build passed on the local warehouse: 4 tables, 1 view, 17 data tests and 1 unit test.

## Scope of Change
- `packages/ingestion/src/ingestion/osm/outdoors.py`: the loader, one cloud file per layer, restartable.
- dbt: `outdoor_place`, `nearby_place`, `int_map_point_area`, `census_tract_zip`, the `private_shelter_terms` macro, contracts and tests.
- `api/routes/my_block.py`, with tests, and the generated API types.
- Docs: the source page, the citations line and the My block page.

## Findings
### 🔴 Blocking
None left. The first run in GitHub failed 15 tests, both causes in this PR and fixed here:
- DuckDB 2 won't measure a length or an area until the order of the coordinates is set. The loader now sets it. The lengths are the same to the last digit on 1.5.3, and the tests pass on 1.5.3 and 2.0.1.
- The private shelter words moved to a macro, and an older test still looked for them in the model. It now reads the macro, and fails if the model stops using it.

### 🟡 Should fix
- A town's deadly crashes are counted two ways: 60 here, by where they happened, and 48 on the traffic safety route, by the town's name. Logged as #5869.

### 🔵 Nits
- A place id we don't hold answers with zeros, not an error.
- The first count for a very large city took up to 9 seconds while the machine was busy, and under half a second after that.

## Rules checked
- **Privacy:** the area is in the request's body, never in an address, log or trace. A shelter with a private location is in no count, also not as a nonprofit; two data tests fail the build otherwise. Nonprofits carry no point or street address.
- **No made-up figures:** parking spaces are added up only where the map has the number.
- **Sources:** Overture (ODbL) and OpenStreetMap are credited on every row. Nothing was read from a host whose robots.txt forbids it.
- **Keys:** primary and foreign keys declared and enforced; years and days are typed.
- **Religion:** nonprofits of every faith and none are treated alike.
