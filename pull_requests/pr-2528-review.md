---
pr: 2528
branch: feat/2520-tml-directory
title: "feat(scrapers): crawl the Texas Municipal League directory for cities and officials"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 24e76f3f14b8d7295c56537cf773d2eee2647982
verdict: approve
---

# PR Review: feat(scrapers): crawl the Texas Municipal League directory for cities and officials

## Summary

Automated review (#648) for PR #2528 on `feat/2520-tml-directory`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/contact_official.odcs.yaml`
- `dbt_project/models/marts/_schema_contact_official.yml`
- `dbt_project/models/marts/contact_official.sql`
- `dbt_project/models/staging/_schema_stg_tml.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_tml__official.sql`
- `packages/ingestion/src/ingestion/tml/__init__.py`
- `packages/ingestion/src/ingestion/tml/directory.py`
- `packages/ingestion/tests/fixtures/tml/city-1299.html`
- `packages/ingestion/tests/fixtures/tml/individual-106378.html`
- `packages/ingestion/tests/fixtures/tml/search-cass.html`
- `packages/ingestion/tests/test_tml_directory.py`
- `packages/scrapers/src/scrapers/tml/__init__.py`
- `packages/scrapers/src/scrapers/tml/directory.py`
- `web_docs/docs/data-sources/tml-directory.md`
- `web_docs/docs/data-sources/usagov-state-local-directories.md`

## CI Status

See the PR checks on `24e76f3f14b8`.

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
