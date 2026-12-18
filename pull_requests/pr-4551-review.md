---
pr: 4551
branch: feat/4225-town-public-safety
title: "feat(town): Public Safety tab lists a place's fire, EMS and police stations (#4225)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 141be43cf8f5291f70b2c2b991d8ef33aa1fb3d9
verdict: approve
---

# PR Review: Public Safety tab (#4225, first half)

## Summary

A new place route serves the USGS fire, EMS and police stations for a city, town or county, and the Your town pages
gain a Public Safety tab after Schools, drawn only when the place has a station.

## Checks

- 7 new API tests pass; ruff clean on the new files.
- tsc clean; the town page tests (40) pass, including the tab order and the empty state.
- Live against the local warehouse: Tuscaloosa returns 11 fire and EMS stations and 5 police stations.

## Rules

- Reads the governed `public` view only; a missing table returns an empty answer rather than an error.
- Privacy: buildings only, no person, call or incident; the source is public domain and credited on the page.
- No fabricated figures: counts come from the rows; an empty place gets no tab, and the page says so if reached directly.
- Router registered in `api/main.py`; API types regenerated.
- Docs updated in the same PR (`your-town-pages.md`), with the source choice recorded as the issue asks.
- `Refs #4225`: Public Notices still needs a source, so the issue stays open.

## Nits

- None.
