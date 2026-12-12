---
pr: 3321
branch: fix/2172-ballot-status
title: "fix(ballot): past measures without a result are not upcoming; add ballot_status and freshness (#2172)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 10be82f832a0c4a7346c13fa47ec8a1d94abbb5d
verdict: approve
---

# PR Review: fix(ballot): past measures without a result are not upcoming; add ballot_status and freshness (#2172)

## Summary

Automated review (#648) for PR #3321 on `fix/2172-ballot-status`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_ballot_measures.py`
- `dbt_project/contracts/ballot_measure_result.odcs.yaml`
- `dbt_project/models/marts/_schema_ballot_measure_result.yml`
- `dbt_project/models/marts/ballot_measure_result.sql`
- `dbt_project/models/marts/legislative_item.sql`
- `tests/test_api_topic_ballot_measures.py`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/ballot-measures-data.md`

## CI Status

See the PR checks on `10be82f832a0`.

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
