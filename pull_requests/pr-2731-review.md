---
pr: 2731
branch: fix/2585-wikidata-websites
title: "fix(dbt): serve state-directory websites so towns get their own URLs"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 547f2201168ef0a02f2d70094ddbd1b1fe3f8d93
verdict: approve
---

# PR Review: fix(dbt): serve state-directory websites so towns get their own URLs

## Summary

Automated review (#648) for PR #2731 on `fix/2585-wikidata-websites`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_intermediate.yml`
- `dbt_project/models/intermediate/int_jurisdiction_websites.sql`
- `dbt_project/models/intermediate/int_state_directory_jurisdiction_url.sql`
- `dbt_project/models/marts/jurisdiction_mapping_analysis.sql`
- `dbt_project/models/marts/jurisdictions.sql`
- `packages/scrapers/src/scrapers/state_directories/crawl.py`
- `web_docs/docs/data-sources/jurisdiction-website-matching.md`

## CI Status

See the PR checks on `547f2201168e`.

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
