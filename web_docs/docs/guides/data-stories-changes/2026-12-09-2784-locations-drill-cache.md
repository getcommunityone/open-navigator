---
title: Data center locations survive a drill into a state and back
description: The national and drilled home maps share one cached site list in one shape, so the locations layer no longer vanishes after a click on a state or a return to the country.
---

# Data center locations survive a drill into a state and back

Issue #2784 (owner report, 9 December 2026).

**What was wrong.** With Data center locations on, clicking a state on the national map opened the state with no sites and no key, and the counties kept their comment colours. Going back to the country showed plain white states with no circles while the map flew back. Opening a state page directly worked.

**Why.** The national squares map and the drilled shape map kept the site list under one React Query key, but in two shapes: the squares cached sites already converted for the map, the shape map cached the raw API rows. Whichever map loaded second converted them again (or not at all) and lost every site's state.

**The fix.** Both maps use one query definition, `dataCenterSitePointsQuery()` in `web_app/src/components/stance/sitePointsQuery.ts`, so the cache always holds `{ items: MapSite[] }`.

**Tests.**
- `sitePointsQuery.test.ts` checks that the rows are converted once, and that a cache filled by either map gives the other its sites. A guard test fails if any other module declares the cache key again.
- `web_app/e2e/locations-drill.check.mjs` is a browser check, run by hand against a running app: `node e2e/locations-drill.check.mjs --base http://localhost:5173`. It covers clicking a state with Locations on, flying back to the country, and pressing National from a state page. It fails on the code before this fix and passes after it.
