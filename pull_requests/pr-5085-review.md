---
pr: 5085
branch: fix/2555-directory-recrawl
title: "fix(dbt): a county's directory link never opens another county's site; record the state re-crawl"
author: jcbowyer
reviewed_at: 2026-12-22
reviewer: github-actions
head_sha: d3c98c8c70735c38a41138914efb9e1eb7cea7ef
verdict: approve
---

# PR Review: fix(dbt): a county's directory link never opens another county's site; record the state re-crawl

## Summary

Automated review (#648) for PR #5085 on `fix/2555-directory-recrawl`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_schema_int_state_directory_jurisdiction_url.yml`
- `dbt_project/models/intermediate/int_state_directory_jurisdiction_url.sql`
- `dbt_project/tests/assert_state_directory_county_not_another_countys_site_2555.sql`
- `web_docs/docs/data-sources/usagov-state-local-directories.md`

## CI Status

See the PR checks on `d3c98c8c7073`.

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
