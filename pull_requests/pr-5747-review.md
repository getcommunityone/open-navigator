---
pr: 5747
branch: fix/5738-right-website-per-place
title: "fix(dbt): a place's website is the one its sources agree on (#5738)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: ba75f291a4ece98b9a672712417f64bb357e2e72
verdict: approve
---

# PR Review: fix(dbt): a place's website is the one its sources agree on (#5738)

## Summary

Automated review (#648) for PR #5747 on `fix/5738-right-website-per-place`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_schema_int_jurisdiction_best_website.yml`
- `dbt_project/models/intermediate/int_jurisdiction_best_website.sql`
- `dbt_project/models/marts/_schema_jurisdictions.yml`
- `dbt_project/models/marts/jurisdictions.sql`
- `dbt_project/seeds/jurisdiction_website_url_overrides.csv`
- `packages/ingestion/src/ingestion/jurisdiction_urls/check.py`
- `packages/ingestion/tests/test_jurisdiction_url_check.py`
- `web_docs/docs/development/which-website-a-place-gets.md`

## CI Status

See the PR checks on `ba75f291a4ec`.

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
