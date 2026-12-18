---
pr: 4536
branch: feat/4468-town-population
title: "feat(census): town and township population from the Census estimates (#4468)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 6b367031788eabb91aacc59cb671df7d4e63fa09
verdict: approve
---

# PR Review: town and township population (#4468, third part)

## Summary

Loads the Census vintage 2025 subcounty population estimates to bronze and uses them in `jurisdictions` for towns and
townships, which the ACS table never held. The SQL change was checked read-only; the table itself was not rebuilt.

## Checks

- The compiled `jurisdictions` query, read-only: townships with a population 0 → 21,006; 16,193 of 16,203 township
  governments match; city and county counts unchanged.
- Loader tests (3), report tests (26), ODCS and protected-tag tests (34) pass; ruff clean on changed files.
- ODCS regenerated for the changed `jurisdictions` description.

## Rules

- `jurisdictions` is `protected_after_drop`: not rebuilt here; the PR says the owner's build fills it.
- No fabricated data: an empty Census cell stays NULL, never 0.
- Python is ingestion only; the join is in dbt. New code in `packages/`.
- One public Census file, fetched once with an `open-navigator` user agent.

## Nits

- `bronze_census_subcounty_population` also keeps cities (162) for a later check against ACS; nothing reads them yet.
