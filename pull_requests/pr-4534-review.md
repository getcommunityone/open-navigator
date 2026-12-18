---
pr: 4534
branch: feat/4468-cbsa-county
title: "feat(census): load the metro and micro area delineation and build cbsa_county (#4468)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: d6b70bee367f9de37619d6d8e87e5b89bbdba2ed
verdict: approve
---

# PR Review: CBSA delineation and cbsa_county (#4468, first part)

## Summary

A `load_` ingestion module in `packages/` lands the Census July 2023 CBSA delineation in bronze, and a contracted gold
mart gives each county its metro or micro area. It is the first of three parts of #4468 (Refs, not Closes).

## Checks

- Loaded and built on the local warehouse: 1,915 counties, 935 areas (393 metropolitan, 542 micropolitan); every county
  and every first principal city matched a jurisdiction. dbt build PASS=23.
- Reader tests (3) pass; ruff clean; ODCS and protected-tag tests pass.
- The reader refuses a file whose header row moved, so a layout change fails loudly instead of loading wrong columns.

## Rules

- Data standards: explicit PK and FKs; `state_code` and `state` both present; `delineation_year` is an integer.
- Python is ingestion only; the join to jurisdictions is in dbt. New code is in `packages/`, not `scripts/`.
- Scraping: one public Census file pair, fetched once with an `open-navigator` user agent, then read from cache.
- No personal data. Not served; no Neon or Lakebase publish.
- Big jobs: two small files (220 KB).

## Nits

None.
