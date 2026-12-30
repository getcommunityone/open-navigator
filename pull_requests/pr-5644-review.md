---
pr: 5644
branch: feat/5639-map-address-search
title: "feat(maps): search an address on every map and see the topic's places around it"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: e787a3fc1eae8f06fbca0a031a465c5aff8ac438
verdict: approve-with-nits
---

# PR 5644 review

## Summary
The search box on every Maps view takes an address again, as the older map did. The pin opens the streets with their buildings,
Streets / Satellite and the county and ZIP code outlines, and the open topic's places are drawn around it. The address is
looked up once by the Census Bureau and kept nowhere.

![A data center site near a city hall, on a computer](https://github.com/getcommunityone/open-navigator/blob/14e00814f4320a962b2f00d3e070deb16dda8a0a/pull_requests/assets/5644/address-computer.png?raw=true)
![The search box, the streets and the satellite view on a phone](https://github.com/getcommunityone/open-navigator/blob/14e00814f4320a962b2f00d3e070deb16dda8a0a/pull_requests/assets/5644/address-phone.png?raw=true)

## Scope of Change
- API: `POST /api/geocode/address`, with its own rate limit (20 a minute). Types regenerated. No table or model changes.
- Web: `MapPlaceSearch` (the address path), `PinnedStreets` / `PinnedView` (the pinned view), `SpotLayer` (one pin, inside the shared
  base map), and the Maps page. `CensusDrilldownLocalView` is replaced, with its switch, outlines, tile message and way back kept.
- Docs: the privacy policy, the privacy rules page, the Maps guide, site navigation and two citations.

## CI Status
Read on the PR's Checks tab; merged only with every required check green.

## Findings
### 🔴 Blocking
None.

### 🟡 Important
None.

### 🔵 Nits
- Around a pin near a state line, cameras, crashes, health centers and venues show only the pin's own state. The server groups
  those by state. The guide says so.
- Zoomed far out, the ZIP code labels crowd each other, as they did on the older map.
- After "Find this address" is pressed from a keyboard, focus stays on that button while its panel closes; the next Tab goes on
  to the map.

## Neutrality and privacy
- **The one place that asks for an address** is the owner's exception to #4340 (29 December 2026), and the docs say so. Who governs,
  Near my home, the home box and the town picker still refuse one.
- **Where the address goes:** a request body, the Census Geocoder, and the page's memory. Checked by tests: no log at any level,
  no request trace, no shared cache, no error text, no storage, no analytics, no web address. Outgoing requests aren't traced,
  and a test keeps it that way. A house number shorter than a ZIP code is no longer sent to the place search either.
- **OpenStreetMap and Esri** serve the map pictures, so they can see which area is looked at. The privacy policy now says it.
- **Nobody is tied to a home:** the card has the address only. A test checks for owner, parcel, value and tax words.
- The nearest place is a distance from our own list ("on our map"), with how it is measured behind the ⓘ. Domestic violence
  shelters stay out, and the note saying so is beside the map.

CodeQL flagged one line on the first push: a test helper in `PinnedStreets.test.tsx` that stripped tags with a single pattern. The helper now reads the title's text directly (36 passed, 0 failed in that file). No served code was involved.

## Verification
- `pytest` on the new route: 17 passed. With the place search and Near my home tests: 57.
- `vitest` on the explorer, stance and chart folders, the search and the lookup: 828 passed, 0 failed. `npx tsc --noEmit`: exit 0.
- Browser, 1440 and 390 px, with a city hall's address: data centers, cameras, a topic's meeting map and Community data; a
  town, a state, an address that doesn't exist; Back by our button and by the browser. No page errors. The test API's log
  (344 lines) had no line with the address or its exact spot.
