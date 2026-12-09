---
pr: 2744
branch: fix/2728-wikidata-queries
title: "fix(ingestion): Wikidata queries return real places and counties, matched by full FIPS"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 99707a4d24684cccfa02185531a2d9a375c3c4ae
verdict: approve
---

# PR Review: fix(ingestion): Wikidata queries return real places and counties, matched by full FIPS

## Summary

Automated review (#648) for PR #2744 on `fix/2728-wikidata-queries`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/int_wikidata__jurisdictions_enriched.sql`
- `packages/ingestion/src/ingestion/wikidata/download.py`
- `packages/ingestion/src/ingestion/wikidata/enrichment.py`
- `packages/ingestion/tests/test_wikidata_download_queries.py`
- `packages/ingestion/tests/test_wikidata_enrichment_pipeline.py`
- `web_docs/docs/data-sources/jurisdiction-website-matching.md`

## CI Status

See the PR checks on `99707a4d2468`.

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
