---
pr: 5789
branch: feat/3052-read-official-pages
title: "feat(officials): read council members from government websites into contact_official (#3052)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 89f10df08c7cf05bb8d647ebe053cfd06795a622
verdict: approve
---

# PR Review: feat(officials): read council members from government websites into contact_official (#3052)

## Summary

Automated review (#648) for PR #5789 on `feat/3052-read-official-pages`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/contact_official.odcs.yaml`
- `dbt_project/dbt_project.yml`
- `dbt_project/macros/ensure_official_page_tables.sql`
- `dbt_project/models/intermediate/_schema_int_official_page.yml`
- `dbt_project/models/intermediate/int_official_page__council.sql`
- `dbt_project/models/marts/_schema_contact_official.yml`
- `dbt_project/models/marts/contact_official.sql`
- `dbt_project/models/staging/_schema_stg_official_page.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_official_page__council.sql`
- `packages/scrapers/src/scrapers/officials/crawl.py`
- `packages/scrapers/src/scrapers/officials/read_pages.py`
- `packages/scrapers/src/scrapers/officials/roster.py`
- `packages/scrapers/tests/test_council_crawl_3052.py`
- `packages/scrapers/tests/test_council_roster_3052.py`
- `web_docs/docs/development/official-directory-pages.md`

## CI Status

See the PR checks on `89f10df08c7c`.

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
