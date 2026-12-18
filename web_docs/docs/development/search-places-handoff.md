---
sidebar_position: 35
title: Search ↔ Places handoff
description: Banner and empty-state links from unified search Jurisdictions to the Places browser — never an automatic redirect — and where a jurisdiction hit links.
---

# Search ↔ Places handoff

The Places page (`/jurisdictions`) is the right browser for cities, counties,
states, and school boards. Unified search (`/search`) already has a
**Jurisdictions** result type and tab, but people do not reliably find Places
from search.

This design adds **user-chosen** links from search into Places. There is no
automatic redirect.

Issue: [#646](https://github.com/getcommunityone/open-navigator/issues/646).

## In short

- **Banner** when the Jurisdictions tab is selected, or when Advanced →
  Jurisdictions is checked: **“Browse all places →”** links to `/jurisdictions`,
  carrying `q`, `state`, and the selected levels (as `levels`) when set.
- **Empty state** when the Jurisdictions leg has **0 hits** and `q` is
  **non-empty**: name the query in the message and link to Places with the same
  `q`, `state`, and levels. Keep any “place-like” heuristic simple; the wording
  must still make sense if the guess is wrong (invite to browse Places — do not
  claim “we detected a city”).
- **Always a link the person chooses** — never navigate away from `/search`
  without a click.
- **Do not** add a separate “Places” entry to the result-type filter list. That
  list only filters search legs. The handoff is banner / empty-state CTA only.

## Where each piece lives

| Piece | Where | What it does |
|---|---|---|
| Places browser | `web_app/src/pages/JurisdictionsSearch.tsx` | Level pills, map, chips; unchanged as the place browser |
| Unified search | `web_app/src/pages/UnifiedSearch.tsx` | Banner + empty-state CTA |
| Link helper | `web_app/src/lib/placesBrowseUrl.ts` | `placesBrowseUrl` builds `/jurisdictions?q=&state=&levels=`; `placesHandoffMode` decides banner, empty state or nothing |
| Banner and empty state | `web_app/src/components/search/PlacesHandoff.tsx` | The two links, above the results |

## Contract

### `placesBrowseUrl`

Inputs: `q?: string`, `state?: string`, `jurisdiction_levels?: string` (comma list,
same vocabulary as the API: `city`, `county`, `state`, `school_district`, …).

Output: path `/jurisdictions` plus only the params that are non-empty. The input keeps the search API's name
`jurisdiction_levels`, but the output parameter is **`levels`**: that is what the Places page reads
(`JurisdictionsSearch.tsx`, `searchParams.get('levels')`), and it drops any value that isn't one of its own level ids,
so a mismatched name or value silently loses the filter. Does not
invent a city or level. Scope on Places must match these params (site-wide
scope-label rule). Places does not read `?county=` (#4151): the search API ignores
that name, so a county chip would claim a filter the list does not apply. A county
government is still a level (`levels=county`). A special-district list narrowed to
one county still uses `district_county`.

### Banner

Show when either:

1. The active results tab is **Jurisdictions**, or  
2. Advanced filters have **Jurisdictions** checked (even if another tab is
   active — keep the banner discoverable while that type is in the filter set).

Copy: **Browse all places →**. Target: `placesBrowseUrl(...)`.

### Empty state

Show on the Jurisdictions tab (or jurisdictions section) when:

- `type_totals.jurisdictions === 0` (or the jurisdictions result list is empty
  after a completed search), and  
- `q` is non-empty (trimmed).

Message **names the query**, e.g. `No places matched “{q}” in search. Browse
Places for “{q}” →`, linking with the same carried params.

### Explicit non-goals (this issue)

- Multi-select place checkboxes that OR-filter meetings/decisions.
- Adding “Places” as a result-type checkbox.
- Auto-redirect from `/search` to `/jurisdictions` or a place detail page.
- Embedding the Places map inside unified search.
- **Changing jurisdiction search hit URLs** — that is a separate bug (below).

## Scope labels

Whatever `state` / levels Places receives from the handoff must appear in the
Places scope UI the same way a user who typed those filters would see them
(`CLAUDE.md` — scope label matches the active filter).

---

## Built (2026-12-15, #646)

- **When the banner shows.** Every result type is on by default, so "Advanced → Jurisdictions is checked" is read as
  "the person narrowed the types and kept Places". The banner shows on the Places tab, or with a narrowed type set
  that includes Places, once that leg has hits. An ordinary search with every type on shows no banner.
- **Where the empty state shows.** A tab with no hits isn't drawn, so the empty-state link sits above the results.
  It shows when Places was asked for (`?tab=jurisdictions`, or a narrowed type set with Places), the query isn't
  empty, and the Places leg found 0 hits. It also shows when no other type found anything.
- **What is carried.** `q` and `state`. Unified search has no level filter today, so `levels` is carried only when a
  caller passes it.
- **Jurisdiction hit URLs** (formerly #647). `search_jurisdictions_pg` now links a place with a geoid to
  `/jurisdiction/{geoid}/meetings`, the route the Places chips use. A place without a geoid opens the Places browser
  searched for its name (`/jurisdictions?q=<name>`). A special district still links its own website (#2880). Test:
  `tests/test_api_jurisdiction_hit_url_646.py`.

## Places filters (2026-12-16, #4145)

The URL holds every Places filter (`web_app/src/lib/placesFilters.ts`). The chips, the list, the total and the page number
all read it, so they can't disagree. Two filters were added to `/jurisdictions` and to `GET /api/search/`, where they apply
to jurisdictions only:

| Parameter | Places reads | What it keeps |
|---|---|---|
| `min_population` | 10000, 50000, 100000, 500000 or 1000000; anything else is ignored | Places with at least that many people. A place with no population on record is left out. Towns and special districts have none, and the page says so. |
| `has_website` | `true` | Places and special districts with a `website_url` on record |

- **The total is a real count.** A search for jurisdictions alone counts every match (`count_jurisdictions_pg`), built from
  the same conditions as the list, and keeps the count for an hour. Before, the total was the number of rows on the page, so
  the page buttons never showed. A mixed search doesn't run the extra count.
- **The map isn't narrowed** by these two filters, and the page says so when one is on.
- **There is no YouTube or meeting platform filter.** No served column on a place says whether it has either.

Tests: `tests/test_api_places_filters_4145.py`, `web_app/src/lib/placesFilters.test.ts`,
`web_app/src/pages/JurisdictionsSearchFilters.test.tsx`.
