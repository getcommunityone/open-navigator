---
sidebar_position: 50
title: Search cache and query budget
description: How many queries one search sends to the database, and the bounded cache that answers a repeated search from memory (#4139).
---

# Search cache and query budget

Production reads from a small Lakebase database (0.5 to 2 CU, asleep after 5 idle minutes; see
[Lakebase production](../deployment/lakebase-production.md)). One person's search used to send it about 30 to 45
queries at once, and nothing was reused. This page records the budget per search and the cache that answers a
repeat (#4139). The missing indexes and the home picker's waiting are #4140.

## The query budget per search

Each `/api/search` type runs one row query, plus one count query when it has one.

| Step | Before | Now |
|---|---|---|
| Typing in the box (`search-preview`) | 9 types, about 16 queries per pause | 4 types (meetings, decisions, leaders, bills), at most 8; plus one short lookup of towns by name or ZIP (`search-towns`, #5568) |
| Pressing search (`search-tab-counts`) | every selected type, rows **and** counts, up to about 30 | `counts_only=true`: counts only, about 15; plus one `limit=1` call for the few types with no count query |
| One kind's list (`unified-search`) | 1 row query + 1 count | unchanged |
| The All view (`unified-search-all`, #5568) | not there | 1 row query + 1 count for each card, asked for as the reader gets near it |
| The same search again, from anyone, within 5 minutes | everything again | none: answered from the cache |

- **Tab counts.** `counts_only=true` (#1225) skips every row search and snippet and returns the same real totals.
  It leaves out a type it can't count that way: grants with no place, leaders with no query or
  place, and any count that failed or timed out. Places are counted since #5568. For just those types the site makes one more `limit=1` call without
  `counts_only`, the form the old call used, so the tabs and their numbers stay the same. The nonprod site measured
  the change on 2026-12-16: 1.96 s for the old call, 0.17 s with `counts_only`. Code: `web_app/src/lib/searchTabCounts.ts`.
- **A count that didn't come back keeps its tab (#4162).** If neither call totals a type that was asked for (its
  count took too long), its tab stays, with "—" for its number, as the **Search in** picker shows it. A real count of 0
  still hides the tab, and a zero grand total with such a type is not "No results found". When the active tab's list
  timed out, the API names the type in `timed_out_types` and the page says "This search took too long" with a
  **Try again** button, never "No results found". Code: `web_app/src/lib/searchTabState.ts`; tests:
  `web_app/src/lib/searchTabState.test.ts` and `tests/test_api_search_timed_out_types_4162.py`.
- **A late organization count is left out (#5568).** The list fetches 120 rows for a page of 20, and that length used to stand in
  for the total ("120" for "New York", which has thousands). A full fetch is not a count, so the total stays out and the
  answer isn't kept in the search cache.
- **The headline never counts what is missing (#4267).** With a type left uncounted it says "At least 1,200 results", or
  just "Results" when nothing else was found, never "0 results" (`totalLabel`).
- **The headline counts the tab shown, never a sum (#4567).** It is the active tab's own count, named for what it
  counts ("43 decisions", "124,105 transcript passages"). A sum across types counted the same meeting as a meeting and
  as a transcript (254,119 for "data center"). The page opens on All, with no headline count (#5568); a search of
  one kind opens that kind. The `documents` tab is labelled "Transcript passages", which is what
  its rows are.
- **Typing preview.** Four types instead of nine. The dropdown's footer now reads "See all results", without a
  number: the total of four types would not match the total the full search shows.

## The search cache

`api/search_cache.py` wraps `GET /api/search`. The response cache middleware still leaves `/api/search` out (it
takes free text); this cache is the route's own and bounded.

- **Key:** every parameter, with `q` trimmed, lowercased and its inner spaces collapsed, and `types` sorted, plus the
  data version the response cache already holds in memory. Building the key runs no SQL.
- **Size and age:** at most `SEARCH_CACHE_MAX_ENTRIES` answers (default 512), least recently used out first; each
  kept `SEARCH_CACHE_TTL_S` seconds (default 300). `SEARCH_CACHE_TTL_S=0` turns it off.
- **A publish drops it.** `POST /api/admin/cache-version` clears it with the other inner caches, and the version in
  the key stops an older answer being served under a newer version.
- **Only whole answers.** An answer missing a type because its query failed or timed out is served but never kept,
  and an error is never kept.
- **A count that fails is never 0 (#5887, #5992).** Every `count_*` in `api/routes/search.py` raises on a database error, so
  its total is left out. A table this site doesn't publish is no failure: its total is left out too, and the answer is kept.
- **Nothing per reader.** `/api/search` reads no session, cookie or user, so an answer is the same for everyone. The
  wrapper refuses, at start-up, a route that takes a `Request`, a `Depends()` or a user parameter, so a reader's own
  answer can't be shared by accident.
- **Counts stay real.** A hit returns exactly the answer the database gave, `type_totals` included. A hit echoes the
  caller's own `q`, so "Water" isn't shown back as "water".
- Concurrent identical requests share one run.

Tests: `tests/test_api_search_cache_4139.py` (a repeat runs no query, a new version misses, a partial answer isn't
kept, the bound holds) and `web_app/src/lib/searchTabCounts.test.ts`.

## Still to measure

The issue asks for the SQL count and wall time for typing "water", submitting "water", and submitting "water" with
`state=AL`, against Lakebase, before and after. That needs the production database and is recorded on #4139 once
taken.
