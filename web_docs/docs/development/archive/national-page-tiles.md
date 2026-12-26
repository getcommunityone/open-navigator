---
title: National page tiles
description: What each tile on /stories shows, where its one count comes from, and which topics have no count of their own.
---

:::note
Archived 25 December 2026 (#5360): `/stories` lists headline cards again, so this page describes a layout the site no longer has.
:::

# National page tiles

Issue [#5250](https://github.com/getcommunityone/open-navigator/issues/5250), step 3 of the new layout. The page is
`/stories`, which the **National** half of the header switch opens. Data stories sit here, not in the top menu.

## What is on the page, in order

The look follows the owner's design (December 24, 2026): dark picture tiles, four across on a computer and one across
on a phone.

1. The title: "Data Stories" for the whole country, "Data Stories · Alabama" when a place is chosen.
2. The **Data Maps Explorer** tile, which opens the map.
3. Eight picture tiles, one per topic. The whole tile opens the topic, with the place kept in the address.
4. **Coming soon**, then a link to every topic.
5. **More ways to look across the country**: compare communities, the decisions map, state bills and all places.
6. The picture credit and the nonprofit line.

## What a topic tile shows

- **Its name**, over the topic's picture.
- **One real count of the thing itself**, where we hold one, with its source under it and an ⓘ that says what it leaves out.
- **A small meetings line**: the meetings on record for the place in the title.
- **What you can do there**, such as "Find clinics and care".

Counts of things are kept by state. On a town's page the tile says the state's name ("12 shelters in Alabama"), while the
meetings line still names the town.

| Topic | Count | From |
|---|---|---|
| Data centers | Sites planned, being built or running | `/api/data-centers/sites` |
| License plate cameras | Mapped cameras | `/api/alpr-cameras/states` |
| Homelessness and shelters | Shelters with a public address | `/api/homeless-resources/shelter-states` |
| Traffic safety | Deadly crashes, with the years covered | `/api/traffic-safety/crash-states` |
| Things to do | Parks and venues | `/api/entertainment/location-states` |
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
