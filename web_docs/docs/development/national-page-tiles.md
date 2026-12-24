---
title: National page tiles
description: What each tile on /stories shows, where its one count comes from, and which topics have no count of their own.
---

# National page tiles

Issue [#5250](https://github.com/getcommunityone/open-navigator/issues/5250), step 3 of the new layout. The page is
`/stories`, which the **National** half of the header switch opens. Data stories sit here, not in the top menu.

## What is on the page, in order

1. The breadcrumb and the title, which names the place in the address.
2. The **Data Maps Explorer** tile, which opens the map.
3. One tile per topic. The whole tile opens the topic, with the place kept in the address. There are no pills or buttons.
4. "What the data center records cover", the full topic list and the nonprofit line.

## What a topic tile shows

- **Its name.**
- **One real count of the thing itself**, where we hold one, with an ⓘ that says where it comes from and what it leaves out.
- **A small meetings line** at the bottom: the meetings on record for the place in the title.

Counts of things are kept by state. On a town's page the tile says the state's name ("12 shelters in Alabama"), while the
meetings line still names the town.

| Topic | Count | From |
|---|---|---|
| Data centers | Sites planned, being built or running | `/api/data-centers/sites` |
| License plate cameras | Mapped cameras | `/api/alpr-cameras/states` |
| Homelessness and shelters | Shelters with a public address | `/api/homeless-resources/shelter-states` |
| Traffic safety | Deadly crashes, with the years covered | `/api/traffic-safety/crash-states` |
| Entertainment | Music venues and arenas | `/api/entertainment/location-states` |
| Parks funding | Parks | `/api/entertainment/location-states` |
| Access to health care | Health centers | `/api/health/center-states` |
| Jobs and workforce | American Job Centers | `/api/job-resources/points` |
| Fire and EMS, Police staffing | Stations | `/api/public-safety/station-states` |

**Every other topic has no count of its own**, short-term rentals included: no source we hold counts the rentals. Those
tiles show the topic's one-line description. So does a tile whose count fails to load. Nothing is estimated.

## Rules

- A count uses the same source and rule as the home card or the topic's map, so the numbers match (`AGENTS.md`, #5103).
- A shelter that keeps its location private is never counted: `shelter-states` and `shelter-points` share one filter.
- To add a count, add the topic to `web_app/src/utils/topicThings.ts` with its source and what it leaves out.
