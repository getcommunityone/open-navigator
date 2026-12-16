---
title: DC and the territories as pills under the story maps
description: The story box maps list DC, Puerto Rico, Guam, the U.S. Virgin Islands, American Samoa and the Northern Mariana Islands as pills under the map.
---

# DC and the territories as pills under the story maps

[#1137](https://github.com/getcommunityone/open-navigator/issues/1137). The national box map on the home page and on
each topic story now has a row of pills under it: **DC, PR, GU, VI, AS, MP**. The territories have no shape on the map,
and DC is one tiny box, so the pills make them findable.

- Each pill shows the place's abbreviation; its full name and its meeting count are in the tooltip and read out by
  screen readers.
- A pill's small swatch has the colour one box of that place would have on the map, from the same real counts and the
  same key.
- A place with no meetings on the topic is muted, says "0 meetings" and can't be clicked. No colour is shown for it.
- One click or tap opens the place's story. DC's pill does exactly what a DC box does. A territory has no county map,
  so its pill always opens its story, and that story's map says "No map of Puerto Rico is available yet, so the whole
  country is shown" with its meeting count.
- The pills are not shown on a zoomed state map or on a locations layer. A map can turn them off with
  `territories={false}`.

Code: `web_app/src/components/home/TerritoryPills.tsx`, `TERRITORY_CODES` and `TERRITORY_NAMES` in
`web_app/src/lib/usStates.ts`. Tests: `TerritoryPills.test.tsx`.
