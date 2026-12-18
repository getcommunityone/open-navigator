---
pr: 4546
branch: feat/3128-care-location-api
title: "feat(api): care locations on the health cluster route, with kinds (#3128)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 4a5053bbc2ac8839d871ede99aefc0140ebac5b9
verdict: approve-with-nits
---

# PR Review: care locations on the health cluster route (#3128, API)

## Summary

The health cluster route reads `care_location`, clusters by kind, and takes a `kinds=` filter that defaults to health
centers, so today's map is unchanged until the UI slice asks for hospitals.

## Checks

- 12 route tests pass (6 new): both kinds with their credits, hospitals only, unknown kind 422, cache key, the
  `homeless_resource` fallback, hospitals only before publish. API types regenerated.
- The cluster SQL ran against the local warehouse (southeast box): 1,875 health centers, 757 hospitals.

## Rules

- Reads `public` only. Every point is a real source row; nothing filled in. Each kind names its source (HRSA, HIFLD).
- The fallback never claims hospitals it didn't read (`kinds` says `health_center`).
- Docs updated in the same PR; the issue's contract (`kind` on each point, `kinds=` filter) is met.

## Nits

- `center-states` still fits a state's map to its health centers only; fine until the UI draws hospitals by default.
- The HIFLD credit links the ArcGIS item page the loader downloads from (`ingestion.hifld.download`).
