---
pr: 4545
branch: feat/3117-survey-zcta-api-2
title: "feat(api): a county's ZIP-area survey estimates on the survey map route (#3117)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 8dbbd347359ab5bcef6a697425402e3804ca045a
verdict: approve
---

# PR Review: ZIP areas on the survey map route (#3117, API)

## Summary

Adds an optional `county_fips` to the survey map route and returns that county's ZIP-area estimates as `zctas`.

## Checks

- 11 route tests pass (5 new): county, none, state-level measure, missing table, bad FIPS. Types regenerated and in sync.

## Rules

- Reads `public` only; nothing filled in (no row, no estimate); a missing table degrades to the county map.
- Docs updated in the same PR; contract names match the issue.

## Nits

- None.
