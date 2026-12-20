---
pr: 4851
branch: fix/4839-loc-heading-wikidata-429
title: "fix(places): log Wikidata 429 details and add wbgetentities/batch flags (#4839)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: bf049275c403bcdd08b4f8bbb7f4de8d92e3a60f
verdict: approve
---

# PR Review: fix(places): log Wikidata 429 details and add wbgetentities/batch flags (#4839)

## Summary

Automated review (#648) for PR #4851 on `fix/4839-loc-heading-wikidata-429`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/wikidata/place_loc_names.py`
- `packages/ingestion/tests/test_wikidata_place_loc_names_4756.py`
- `web_docs/docs/data-sources/library-of-congress-place-names.md`

## CI Status

See the PR checks on `bf049275c403`.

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
