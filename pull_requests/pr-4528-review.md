---
pr: 4528
branch: feat/4404-legislative-districts
title: "feat(places): state house, state senate and US House district for any point (#4404)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: ff12f5983f4ab8feed32fbf19abc617ce6682021
verdict: approve-with-nits
---

# PR Review: state and U.S. House districts for any point (#4404)

## Summary

Loads the Census 2025 SLDU, SLDL and CD119 cartographic files into bronze and serves two new marts:
`legislative_district` (one row per layer and district) and `legislative_district_member` (current Open States seats
matched by district name). It adds `POST /api/governing-body/districts`, which uses the Census Geocoder the way
`POST /api/governing-body` does, and a button on the town Government tab under the council answer, or under "no council
map yet". The issue's Done-when lines are met: bronze is loaded with source and vintage, the served mart answers for any
state, members are named only where held, and the docs page names the source and vintage. The contract change (no
served `geom`) is recorded as a dated line on the issue and in the docs.

## Checks

- dbt run and test of the three models: 25 passed. 7,302 of 7,387 current seats match a district.
- Live: Tuscaloosa and Concord NH points answer all three layers with the expected members.
- pytest 461 passed (route, contracts, serving lists); vitest 24 passed; tsc and eslint clean.

## Rules

- **Privacy:** the point goes only in a POST body, is refused with an address, and is not logged, traced or cached.
  Tests prove nothing of the point survives a failed lookup. The page says, beside the button, that the spot is sent
  once to the Census lookup and not kept. The council finder's caption no longer claims nothing is ever sent.
- **Neutrality:** officials are named in their role only, with no party, rating or contact prompt. Every member of a
  multi-member district is shown the same way.
- **Data:** PK on both marts and FKs on the member table; `state_code` and `state` are both present. No `dim_`/`fact_`
  names. No `protected_after_drop` model was rebuilt (`body_membership`, `governing_body` and `legislator` are only read).
- **No fabricated data:** an unmatched seat says "We don't have who holds this seat yet". Test fixtures use made-up
  GEOIDs in state 99.

## Nits

- `legislative_district_member.person_id` is null for state legislators today, because Open States seats have no
  person page, so names render as plain text. Linking them waits on legislator pages.
- `api.types.ts` also picks up the donation webhook routes that main's generated types were missing.
