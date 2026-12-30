---
pr: 5745
issue: 4448
branch: feat/4448-towns-without-agendas
title: "feat(scrapers): search for agenda sites only where recordings have none (#4448)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: d21d055793606b5ae2f721c184925423d6c639ef
verdict: approve-with-nits
---

# PR Review: search for agenda sites only where recordings have none (#4448)

## Summary

The vendor portal search can look only at places that have recordings and no agendas, and accepts the portals of large cities
whose page doesn't say their state.

## Scope of Change

- `scrapers.discovery.vendor_sweep`: `--needs-agendas`, `--recheck-rejected`, how a page is judged, name lookups, stop rules.
- Docs: `vendor-portal-sweeps.md`.

## Findings

One independent review of the first version. The fixes were checked by tests that fail on the old code, not by a second reviewer.

### 🔴 Blocking

None left. The review found three, all fixed:

- A PrimeGov page that named another government ("City of Clovis" for Fresno) was still accepted as the place's. Now it is turned down.
- `sandiego` was accepted for both the city and the county. Now it goes to a person.
- A large place's name on another state's or province's page ("Cambridge, Ontario" for Cambridge, Massachusetts) was accepted. Now it is turned down.

The 28 PrimeGov portals found before the fix were opened again under the new rules: all 28 stand.

### 🟡 Worth fixing

All fixed:

- Refusals that alternated with answers never stopped the CivicPlus search. Ten among the last 20 sites now do, and those towns are asked again another day.
- One passing failure of our resolver sent every later name to the public one. It now takes three, and the public one is told who we are.
- The new options and the order of the first database read had no real test. They do now.

### 🔵 Nits

- Fixed: a name and state that spell another place ("victor" + "ia"), and three wordings in the docs.
- Left, from before this change: a find is logged as checked just before it is written to the warehouse, so a failed write would be skipped on the next run.

## Rules checked

- Identifies as `open-navigator`, one request at a time per vendor, stops on 403, 429 or a bot check, no login.
