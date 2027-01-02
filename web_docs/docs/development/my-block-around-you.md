---
title: "My block: what is around a reader"
description: How My block counts and lists cameras, services, parks, parking and more for a neighborhood, ZIP and town.
---

# My block: what is around a reader

My block shows two things about where a reader lives: the meeting clips about it
([Reels](./reels-design.md#clips-near-the-reader)), and the places our maps hold there. This page is about the places
([#5848](https://github.com/getcommunityone/open-navigator/issues/5848), asked for by the owner on 30 December 2026: "a
geographic explorer for civic activity, rather than a list of property questions").

## The answer

`POST /api/my-block` takes the narrowest area the reader's device or saved neighborhood gives (one of `block`, `block_group` or
`tract`), with an optional `zip` and `place` (the town's `jurisdiction_id`). It also takes `level`, `kinds`, `since` and `limit`.
The area is never in the address, a log, a trace or the answer.

| Level | On screen | What counts |
|---|---|---|
| `block_group`, `tract` | Neighborhood | The few blocks around the reader, then the Census tract |
| `zip` | ZIP | The ZIP given, else the main ZIP of the tract |
| `place` | Town | The city, New England town, township or county |

There is no level for a single block: we hold no block outlines. Clips do have one. A list holds at most 500 of each kind.

`levels` says how many of each kind there are at every level, narrowest first. `items` lists one level: the one asked for, else
the narrowest that has anything. A level with none says 0 and is never filled from further out. The rest says what a count can't:

- **`wider_only`:** kinds counted by ZIP and town, never by neighborhood. Today that is nonprofits.
- **`known_by_town_only`:** how many of a level's records are known by ZIP or town alone, so the narrower levels leave them out.
- **`undated`:** kinds `since` can't filter, because they are what stands there now. Only fatal crashes have a date.
- **`newest`, `oldest`:** the newest and oldest crash we hold anywhere, so a count says its years and "none this year" isn't read as good news when the source hasn't got there yet.
- **`unavailable`:** kinds that couldn't be read. That is not the same as none.

## On screen

"What is around you" (`web_app/src/components/block/AroundYou.tsx`,
[#5864](https://github.com/getcommunityone/open-navigator/issues/5864)) is on Home under My block, for a signed-in reader with a
saved neighborhood, and on `/near-home` after an address, an intersection, "Use my location" or a ZIP code, signed in or not. Reels under My block links to it.

- It opens on the narrowest area that has anything. The buttons zoom out: Neighborhood, Wider neighborhood, ZIP code, the town.
- Each kind is a button with its count. One kind at a time is on the map and in the list.
- **Parking** says how many spaces the map records, in how many of the areas, and how many of them are by permit or for
  customers. **Biking** is in miles, because a path is mapped
  in many short pieces.
- The time choice is for deadly crashes alone. It counts back from the newest crash we hold, not from today, and changes the title,
  the map and the list. The buttons stay on every year we hold, and say which.
- **Cameras** are listed by maker, with how many of each.
- A kind with none in the area is said to have none, unless a wider area holds one known only by its town: then it says we can't
  tell. With no ZIP code given, the ZIP level is called "the main ZIP code of your area".
- The ⓘ beside each title says what is counted, from which list, and what is left out.
- The area is in the request's body and, between our own pages, in the browser's history step. It is never in an address, storage
  or analytics, and the page never prints it.

## Finding your block by address or corner

Most people know their address, or the nearest corner, and not their Census block. So the first box on `/near-home` is "Your address, or
the nearest intersection" (owner, 2027-01-02, [#6107](https://github.com/getcommunityone/open-navigator/issues/6107)).

- **An address** goes straight to its block. The page shows the whole block outlined on a street map, however big it is, with a
  pin on the home, and what is near it follows. (Until 2 January 2027 it drew its own picture, at most 380 metres each way from
  the block's middle, so a big block showed an empty middle and none of the streets in its name.)
- **An intersection** ("Main St and 2nd Ave, Springfield IL") shows a street map of the blocks that meet there, numbered, and the same
  blocks as buttons: "Northeast of the corner", then its streets. The reader picks theirs.
- `POST /api/near-home/find` (`api/block_finder.py`) asks the Census Geocoder once. It knows addresses and intersections alike. Then
  it asks the Bureau's map service for the block outlines and the streets round them. That service sometimes hangs, so a request
  that takes more than 4 seconds is sent again, up to 3 times. With no outline an address still gets its block.
- **Names work anywhere in the country,** because the streets are read for the blocks asked about. A block is
  "bounded by" its streets when they go round at least half of it, else
  "along" them, and with none it goes by its Census number. A block needs no 10 homes here: that rule is for naming someone
  else's home, and here readers are told about their own.
- A road with a route number and a name goes by its name: University Blvd, not State Rte 215.
- **How far from home** (owner, 2 January 2027). With an address, the home is on every map on the page, each place says how far it
  is in a straight line, the list starts with the nearest, and a line says how far the nearest one is. That line shows only when
  every place on record was sent, because a nearer one could be missing otherwise. Distances are to a tenth of a mile: the
  Census Bureau places an address along its street, not on its roof. The browser works these out, so the home is not sent again.
- **Within 1, 10 or 25 miles** are buttons over the list of decisions, food, shelter, health care, job centers and data centers.
  `POST /api/near-home` takes `radius_miles` (1, 10 or 25) with a point; a ZIP code has no distance.
- **Save my home** keeps the address, its point and its block in the reader's own browser, one for each account. The page then opens
  on it with no look-up. It goes off the page at sign-out, and "Remove my home" deletes it (`web_app/src/utils/savedHome.ts`).
- What the reader types is not kept by us: [Privacy and data ethics](./privacy-and-data-ethics.md).

## Finding your block on a map

A browser doesn't always give a location: it refuses on a page that isn't https, and a reader may say no. After a ZIP code is
looked up on `/near-home`, a map opens on it ([#5965](https://github.com/getcommunityone/open-navigator/issues/5965)). It works
like our other shape maps ([#6098](https://github.com/getcommunityone/open-navigator/issues/6098), asked for by the owner on
1 January 2027):

1. **The ZIP code**, as shaded parts: one for each 2020 Census tract people live in, with its name on it ("North Springfield near
   Main St"). There is no street map at this level. A ZIP code of one part skips it.
2. **The blocks** of the part pressed, after a smooth zoom (none for a reader who asked for less motion). Streets and buildings
   show under them from here on.
3. **One block.** The page says what it is called, and "This is my block" gives the answer, "Your block", from a
   point inside that block.

What an area is called follows the rule for a private home (owner, 29 December 2026: 10 homes or more, else the tract):

| The block | Its name |
|---|---|
| 10 or more homes, and named streets go round at least half of it | "the Census block bounded by 6th St, 7th St and 19th Ave (ZIP 35401)" |
| 10 or more homes, and named streets on less of it | "the Census block along 6th St (ZIP 35401)". Only this map says "along" |
| Fewer than 10 homes, or no street we can name | its tract: "southwest Springfield near Main St and I-20". The page says why |
| In a county whose streets aren't loaded | "Census tract 125.02" |

- The names come from `public.zip_census_area` (one row per ZIP code and area) through `POST /api/near-home/areas`, with the ZIP
  code in the body. Streets are loaded only for the tracts that hold a home from a meeting record
  (`python -m ingestion.census.block_streets`), so in other places the map shows tract numbers for now.
- We hold no shapes. The reader's browser asks the Census Bureau's map service (TIGERweb) for the ZIP code's outline, its tracts
  and the blocks of the tract pressed. See [what that sends](./privacy-and-data-ethics.md#our-users-data).
  A request with no answer in 5 seconds is dropped and sent again, up to 3 times, because that service sometimes hangs
  ([#6114](https://github.com/getcommunityone/open-navigator/issues/6114)).
- Every part and named block is also a button in a list under the map, for a keyboard, a screen reader or a small phone.
- A ZIP code used only for post office boxes has no homes, and the page says so.
- The map and its library load only after a ZIP code is looked up
  (`web_app/src/components/block/BlockPicker.tsx`, `web_app/src/utils/censusBlocks.ts`).

## Where the places come from

| Table | Kinds |
|---|---|
| `public.nearby_place` | License plate cameras, data centers, food, shelters, health care, job centers, fatal crashes, nonprofits |
| `public.outdoor_place` | Parks, playgrounds, dog parks, nature reserves, sports fields, bike paths and lanes, bike parking, parking, bus stops, car chargers ([source](../data-sources/overture-maps.md)) |

- **Parking spaces** are added up only from the parking areas whose number is on the map, with how many areas that is. We never
  work one out from the size of a lot.
- **Nonprofits** are the 501(c)(3) organizations on the newest IRS list, every faith and none alike, by the ZIP and town of their
  mailing address. Many are registered at somebody's home, so they have no point and no street address here.
- **A shelter that keeps its location private is never here**, not in a count and not as a nonprofit. Two dbt tests fail the build
  otherwise: `nearby_place_private_locations` and `nearby_place_matches_shelters`.
- **Towns:** a place in a city counts for the city. A New England town or a township is matched by its own boundary, and a county's
  places are those in its towns too.
- News and local decisions aren't kinds here. The clips on the same page cover decisions.
