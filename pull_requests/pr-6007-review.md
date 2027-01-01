---
pr: 6007
branch: fix/6006-nightly-county-recap
title: "fix(dbt): special school districts get a county, and recaps leave the recent list the same night (#6006)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: 333fc6580310b574ab839c511cf3527d2438e8a0
verdict: approve
---

# PR Review: fix(dbt): special school districts get a county, and recaps leave the recent list the same night (#6006)

## Summary

Automated review (#648) for PR #6007 on `fix/6006-nightly-county-recap`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_weekly_edition.yml`
- `dbt_project/models/marts/place_county.sql`
- `dbt_project/selectors.yml`
- `packages/hosting/tests/test_topic_nightly_4582.py`
- `web_docs/docs/development/nightly-rebuild-guard.md`
- `web_docs/docs/development/weekly-edition-design.md`

## CI Status

See the PR checks on `333fc6580310`.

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
