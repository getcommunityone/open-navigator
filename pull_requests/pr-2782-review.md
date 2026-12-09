---
pr: 2782
branch: fix/2777-consolidated-city-home
title: "fix(dbt): merged city-county governments live on the city record people search"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: coordinator (Claude Code), against .claude/review-rubric.md
head_sha: see branch head
verdict: approve-with-nits
---

# PR Review: merged city-county governments live on the city record people search

## Summary

Closes #2777. A Census balance place inside a consolidated county becomes the government's home (Nashville,
Louisville, Indianapolis, Augusta, Athens, Butte, Greeley County KS). The county and the places that would have gone
to it point to that record. A reviewed seed gives eight plain display names.

## Scans
- **Secrets, personal data:** none.
- **Fabricated data in a served path:** none. The display names are the governments' own names, each with evidence
  and the issue in the seed.
- **Destructive data changes:** none. Same 82,921 rows; `is_government` flips to true for 7 balance places.

## Checks
- dbt build and relationship tests for the seed, `int_jurisdiction_governing_body` and `jurisdictions` pass. The only
  errors are the two known `gold.alpr_local_group` tests (table not built locally).
- `models.odcs --check`: current.

## Findings

### 🔴 Blocking
None.

### 🟡 Should fix
None.

### 🔵 Nits (left, with reasons)
1. **`is_government` now has a second source** (consolidated home) besides FUNCSTAT. Website coverage (#2577) will
   count the 7 balance places as governments. That's the intent: they are the governments.
2. **The seed is hand-kept.** A new merged government (rare) needs a row. The model rule itself is data-driven;
   without a seed row, only the name stays as Census writes it.
