---
pr: 5635
branch: feat/5631-map-places-pins
title: "feat(web_app): places are cluster pins under each topic, and the maps have plain titles (#5631)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 1a48aba6a5d75635cc0ecd4678c41ced22c9c268
verdict: approve-with-nits
---

# PR Review: places are cluster pins under each topic, and the maps have plain titles (#5631)

## Summary

Maps gains a "Places on the map" group under each topic, drawn as cluster pins, and its titles say the takeaway in plain
words. The tab is "Local issues".

## Scope of Change

- **New:** `placesMaps.ts` (which places, their address and title), `usePlacesData.ts` (the one answer behind every number),
  `PlacesMapView.tsx` (country, state and streets) and `meetingMapTitle.ts`.
- **Changed:** `MeetingTopicsGroup`, `MapKindSwitch`, `MeetingTopicView`, `CensusDrilldownMapPage`, the shared popup width.
- **Removed:** `CameraLocations.tsx`, which shaded states by their camera count.

No API, dbt or data change.

## CI Status

Frontend, docs, backend and API type checks run on this pull request; merged only when green.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

- Puerto Rico has no outline on this map, so its address gives its count in words and no pins.
- The country's circles have no keyboard stop of their own. The state picker and the list beside the map open the same states.
- One shelter in the source has a state code that is no U.S. state. It is in the total and in the line saying what isn't drawn.

## Neutrality and privacy

- A places map's title gives a total and never says which state has the most: such a list also ranks how well a state has been
  mapped. A test checks it.
- Domestic violence shelters stay out, and the page says so. Deadly crashes show no one who was in them.
- Titles about sides say "the public spoke for" or "against", with the share of meetings read, and make no claim for a place.
- Each source and licence is named beside its map.

## Verification

- `npx tsc --noEmit`: clean. 91 tests passed for the maps and 41 for the popups.
- Tests add up the circles, the pins and the list against the title, for sites sent one by one and for places the server groups.
- Looked at all seven maps at 1440 px, and states, streets and a pin's popup at 390 px. No page errors or failed calls.
