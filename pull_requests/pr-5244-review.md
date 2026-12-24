---
pr: 5244
branch: fix/4839-loc-names-full-load
title: "fix(places): name towns, and leave out headings from another state (#4839)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 0a96f16cc4c258c848ec1dd827f1eabea10e31ae
verdict: approve
---

# PR Review: fix(places): name towns, and leave out headings from another state (#4839)

## Summary

Automated review (#648) for PR #5244 on `fix/4839-loc-names-full-load`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/loc_name_letters.sql`
- `dbt_project/models/marts/_schema_place_loc_name.yml`
- `dbt_project/models/marts/place_loc_name.sql`
- `packages/ingestion/src/ingestion/wikidata/place_loc_names.py`
- `packages/ingestion/tests/test_wikidata_place_loc_names_4756.py`
- `web_docs/docs/data-sources/library-of-congress-place-names.md`

## CI Status

See the PR checks on `0a96f16cc4c2`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
