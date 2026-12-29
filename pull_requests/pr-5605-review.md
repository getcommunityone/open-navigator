---
pr: 5605
branch: feat/5601-find-your-town
title: "feat(town): My Town with no town is one box to find it, with Use my location"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 28eb8a745dba87f8d2ac132a435cf10b562b9305
verdict: approve-with-nits
---

# PR Review: Find your town

## Summary

A signed-out reader with no town now gets one short page: a box that takes a city, a county or a ZIP code, Use my location, and one
small example. The layout and order match the Claude mockup, version 66.

| | Before | After |
|---|---|---|
| Computer | ![before](assets/5605/before-computer.png) | ![after](assets/5605/after-computer.png) |
| Phone | ![before](assets/5605/before-phone.png) | ![after](assets/5605/after-phone.png) |

A ZIP code in two places asks which one is home:

![two places](assets/5605/zip-in-two-places-phone.png)

## Scope of Change

The My Town page without a town, its box (`FindTown.tsx`, `findYourTown.ts`), one shared lookup for this box and the header's search,
the reasons a location can fail (`devicePoint.ts`), the example card, tests and two docs pages. No API or data change.

## CI Status

The checks run on the commit that adds this file.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None left. The independent reviewer found and fixed three: part of a ZIP code was guessed as a street number and opened a town in
another state, Tab lost its place while towns were listed, and the example called every town's decisions a council's.

### 🔵 Nit (Minor)

- A town found here is no longer remembered, as the mockup's own line says. My Town asks again until the reader chooses a town.
- This page no longer sends the old `find_my_town` usage count. The not-found page still does.
- The header keeps its own "Choose your town" button over this box; the mockup has none.
- The web tests run without a browser, so typing and the keyboard were checked with a one-off script, not in the repository.

## Neutrality, privacy and content safety

- Location: asked for only when the button is pressed, sent once in a request body, in no address, browser storage or server log. The
  page says where it goes.
- No email is asked for, no street address is taken, and nothing is followed or saved by looking.

## Verification

- 416 related web tests passed; types are clean after merging `main`; 135 related API tests passed.
- In a browser at 320, 390, 768 and 1440 px with real data: 35401 opened Tuscaloosa, 35405 asked which place, a refused location gave one
  line and the box still worked. No sideways scroll.
- All 17 links on the old page are still reached.
