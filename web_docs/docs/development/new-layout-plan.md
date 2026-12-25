---
title: New layout, step by step
description: The six steps that move the site to its new layout, the choices made on the way, and what caused the bugs fixed first.
---

# New layout, step by step

The owner asked for the site to move to a new layout in six steps, each with its own issue and pull request (2026-12-23,
#5243). Existing pages are edited, not rewritten, and nothing that works today is removed: search, filters, browse, maps
and the town tabs all stay.

## Rules for every step

- **Top menu:** your town and National, with Search and Sign in. Data stories sit under National. This replaces the menu in
  the [design system decisions](design-system-decisions.md) section 3.
- **Town pages:** news and meetings come first.
- **Real data only.** A page with no real source is left out and listed in the pull request. No job listings.
- **Private addresses:** an address a shelter keeps private is never shown.

## Steps

1. Bugs (#5243, below).
2. Town pages: what the town said on each topic, then local help; each tab ends with a short "More for [town]".
3. National: Data Maps Explorer first, then one simple tile per topic.
4. Search opens on the topic and place it was opened from, and gains Public help and Events.
5. Data centers gets its own front page and menu, behind a switch that is off by default.
6. The other seven topics, one at a time, the same way.

## Step 1: what caused each data bug

| What a reader saw | Cause | Fix |
| --- | --- | --- |
| Our Town Weekly said "0 decisions found" beside 17 meetings | The count covers only meetings we have read; all 17 were still waiting | The line says "decisions not read yet" when no meeting in the week has been read |
| Browse causes was empty under a count of 5,052 | The list read `bronze` and `gold` tables that production doesn't have; the count read served tables | The list falls back to `public.tag` and the same `browse_*` counts, so the two agree |
| Every Policy map topic showed 0 bills | `rpt_bill_map_aggregate` was rebuilt for trending topics and lost the map's columns | The map counts `public.bills` with the same rules as the bill list, so a state's figure is its list's total. Served bills hold no status or type, so the map shows neither |
| Tuscaloosa's scorecard was blank | The page read only FIPS numbers, and the site links `?state=AL&city=Tuscaloosa` | It reads both. When the bundle has no figures for a place, it says so and shows the state |
| A Florida crime story showed under Atlanta | Every story from an Atlanta news site was linked to Atlanta | A story whose headline names another state, and not the town, is no longer linked (`headline_names_other_state`) |

**What the last fix can't catch.** A headline that names only a city elsewhere ("Miami police…") still counts as local,
because a city name alone doesn't say which state it is in.

**Questions and causes are nationwide.** The menu's question list is a pinned national list, and both endpoints
(`/api/browse/summary` and `/api/browse/top-items`) now return `scope`, so a count under a chosen state reads "meetings
nationwide".
