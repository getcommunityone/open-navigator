---
pr: 2745
branch: feat/2738-coverage-legal-class
title: "feat(dbt): website coverage by each state's legal class and functional status"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 091753887d30e8899d5735f8b8ccd732eb2e8d61
verdict: approve
---

# PR Review: feat(dbt): website coverage by each state's legal class and functional status

## Summary

Automated review (#648) for PR #2745 on `feat/2738-coverage-legal-class`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_jurisdiction_website_coverage.yml`
- `dbt_project/models/marts/jurisdiction_website_coverage.sql`
- `web_docs/docs/data-sources/jurisdiction-website-matching.md`

## CI Status

See the PR checks on `091753887d30`.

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
