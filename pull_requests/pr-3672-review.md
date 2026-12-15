---
pr: 3672
branch: fix/3452-gsa-mailing-city
title: "fix(dbt): stop serving a neighbour's website from a GSA mailing city"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 20257d6a6a04b8a66c1ac69580fdb482be7226c3
verdict: approve
---

# PR Review: fix(dbt): stop serving a neighbour's website from a GSA mailing city

## Summary

Automated review (#648) for PR #3672 on `fix/3452-gsa-mailing-city`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/int_jurisdiction_websites.sql`
- `dbt_project/tests/assert_gsa_mailing_city_not_served.sql`
- `web_docs/docs/data-sources/jurisdiction-website-matching.md`

## CI Status

See the PR checks on `20257d6a6a04`.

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
