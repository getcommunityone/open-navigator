---
title: Conferences screen
sidebar_label: Conferences screen
description: How topic stories map and list homelessness and housing conferences, and where the data comes from.
---

# Conferences screen

**Issue:** [#2189](https://github.com/getcommunityone/open-navigator/issues/2189). Data: [#2181](https://github.com/getcommunityone/open-navigator/issues/2181).

The Homelessness and shelters story has a **Conferences** screen after **Coming up**. It shows the
national and state conferences on homelessness and housing on a map, with one pin per city, and in a
dated list.

- **Source:** `public.conference` and `public.conference_topic_link`, loaded daily from the CoC
  Alliance conference list (`python -m ingestion.conferences.cocalliance`, in the nightly crawl).
  CoC Alliance is credited under the list. Each conference links its organizer's own site.
- **API:** `GET /api/topics/{topic}/conferences?state=&include_past=` (`api/routes/topic_conferences.py`).
  It returns conferences from today on, soonest first. A state view keeps that state's conferences plus
  the national ones, and the label says "California and national".
- **Map:** react-leaflet with OpenStreetMap tiles, one circle per city, sized by how many conferences
  the city has. A conference with no city posted is listed but not mapped, and the screen names it
  ("Not on the map: …").
- **Lazy-loaded:** the panel is loaded only when the screen is opened, because leaflet needs `window`
  at import time.
- **Empty:** a topic with no upcoming conference has no Conferences screen. Only homelessness has any
  today.
- **Not covered yet:** CoC Alliance also lists about 74 conferences with no date announced. They are
  not in its event data, so they are not loaded.
