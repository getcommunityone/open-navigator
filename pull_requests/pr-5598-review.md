---
pr: 5598
branch: fix/5586-who-governs-city-not-school
title: "fix(api): Who governs names the city, never a school district with the same Census number"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 0c639cb585035a09651b0cabc8915f38ba2bac5c
verdict: approve
---

# PR Review: Who governs names the city, never a school district

## Summary

The lookup by Census number now reads cities, towns and counties only, so a city whose number a school district also has is
named as itself.

## Scope of Change

One query in `api/routes/governing_body.py`, used by `/api/governing-body`, its officials list and `/api/near-home`; tests; one
docs page. No table, route or field changes.

## CI Status

The checks run on the commit that adds this file.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None. The other lookups by Census number (`place_scope`, `editions`, `community_sites`, `governing_bodies`, `council_districts`)
sort a city or county before a school district, so they were not affected.

### 🔵 Nit (Minor)

None.

## Neutrality, privacy and giving

The reader's point is still sent in the request body, never stored or logged. The tests use made-up places.

## Verification

- All 71,976 cities, towns and counties on the local database resolve to their own name; 201 did not before.
- Fort Worth, El Paso, Des Moines, Brockton, Berkeley and Tuscaloosa points each name their city.
- 104 tests passed, 8 skipped (they need a live database).
