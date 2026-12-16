---
pr: 4035
branch: fix/4033-census-cog-website-source
title: "fix(dbt): accept census_cog as a website source"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: Claude Opus 5.5 (the author session)
verdict: approve
---

# PR Review: fix(dbt): accept census_cog as a website source

## Summary
One value added to an accepted-values list. The model has written it since #2888. On the built table, no row has a
source outside the new list. No model, column or row changes.

## Scope of Change
- Files changed: 1 (+1 / -1)
- Areas touched: dbt_project (a test)

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean: the change is one test value.

## Findings
- Blocking: none
- Nits: none
