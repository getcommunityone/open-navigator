---
pr: 2064
branch: fix/1469-official-name-exception-state
title: "fix(trends): tie public-official name exception to the official's state_code"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 5845616b270b836da82876b7ac77cd9a934b1bd8
verdict: approve
---

# PR Review: fix(trends): tie public-official name exception to the official's state_code

## Summary

Automated review (#648) for PR #2064 on `fix/1469-official-name-exception-state`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/trending_terms/_schema_trending_terms.yml`
- `dbt_project/models/intermediate/trending_terms/int_trending_term__candidate.sql`
- `dbt_project/models/intermediate/trending_terms/int_trending_term__official_name.sql`
- `dbt_project/models/intermediate/trending_terms/int_trending_term__sample_term.sql`
- `dbt_project/models/marts/trending_term.sql`
- `tests/db/test_trending_official_name_state_1469.py`
- `web_docs/docs/development/trending-terms-and-hot-words.md`

## CI Status

See the PR checks on `5845616b270b`.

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
