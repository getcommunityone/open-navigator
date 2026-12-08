---
pr: 2556
branch: feat/2538-state-directories
title: "feat(scrapers): crawl every state's local-government directory for county and city URLs, and Alabama's county officials"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 9168369ba061fb352d1bb6b2c223f3f5a2e1859f
verdict: approve
---

# PR Review: feat(scrapers): crawl every state's local-government directory for county and city URLs, and Alabama's county officials

## Summary

Automated review (#648) for PR #2556 on `feat/2538-state-directories`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_schema_int_state_directory_jurisdiction_url.yml`
- `dbt_project/models/intermediate/int_state_directory_jurisdiction_url.sql`
- `dbt_project/models/staging/_sources_state_directories.yml`
- `packages/ingestion/src/ingestion/al_sos/__init__.py`
- `packages/ingestion/src/ingestion/al_sos/lookup.py`
- `packages/ingestion/src/ingestion/state_directories/__init__.py`
- `packages/ingestion/src/ingestion/state_directories/links.py`
- `packages/ingestion/src/ingestion/state_directories/names.py`
- `packages/ingestion/tests/fixtures/al_sos/counties.html`
- `packages/ingestion/tests/fixtures/al_sos/county_autauga.html`
- `packages/ingestion/tests/fixtures/al_sos/probate_judges.html`
- `packages/ingestion/tests/fixtures/state_directories/page.html`
- `packages/ingestion/tests/test_al_sos_lookup.py`
- `packages/ingestion/tests/test_state_directories_links.py`
- `packages/scrapers/src/scrapers/al_sos/__init__.py`
- `packages/scrapers/src/scrapers/al_sos/lookup.py`
- `packages/scrapers/src/scrapers/state_directories/__init__.py`
- `packages/scrapers/src/scrapers/state_directories/crawl.py`
- `packages/scrapers/src/scrapers/state_directories/parse.py`
- `web_docs/docs/data-sources/alabama-sos-city-county-lookup.md`
- `web_docs/docs/data-sources/usagov-state-local-directories.md`

## CI Status

See the PR checks on `9168369ba061`.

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
