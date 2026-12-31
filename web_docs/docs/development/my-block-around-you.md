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

There is no level for a single block: we hold no block outlines. Clips do have one.

`levels` says how many of each kind there are at every level, narrowest first. `items` lists one level: the one asked for, else
the narrowest that has anything. A level with none says 0 and is never filled from further out. The rest says what a count can't:

- **`wider_only`:** kinds counted by ZIP and town, never by neighborhood. Today that is nonprofits.
- **`known_by_town_only`:** how many of a level's records are known by ZIP or town alone, so the narrower levels leave them out.
- **`undated`:** kinds `since` can't filter, because they are what stands there now. Only fatal crashes have a date.
- **`newest`:** the newest crash we hold anywhere, so "none this year" isn't read as good news when the source hasn't got there yet.
- **`unavailable`:** kinds that couldn't be read. That is not the same as none.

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
