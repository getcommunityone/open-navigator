---
pr: 4549
branch: feat/2623-cms-hospitals
title: "feat(health): hospitals from CMS Hospital General Information (#2623)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 83a414fb41ee43df320bfdb7c03275ffface0230
verdict: approve
---

# PR Review: hospitals from CMS (#2623, first slice)

## Summary

A loader for CMS Hospital General Information, a staging view, and a `hospital` mart keyed by CCN with county and
map-point links; `hospital_ed_time.ccn` gains its foreign key to it.

## Checks

- Loader tests 5 pass; publish-list and Neon classification tests pass; ODCS regenerated.
- Built locally: 5,435 hospitals, 4,140 linked to points, 5,417 with a county; all dbt tests pass; FK enforced.

## Rules

- New Python is a package CLI module (`ingestion.cms.hospitals`), not `scripts/`.
- Transformations in dbt; PK and FKs declared and enforced; `state_code` and `state` both present.
- Public-domain government source, one request each, `open-navigator` user agent, the dataset id checked first.
- No fabricated data: links only on a unique match, county source recorded, unknown flags stay null.
- No served API change; not synced to hosted databases until a route reads it.
- Docs in the same PR.

## Nits

- None.
