---
pr: 4113
branch: chore/237-retire-ordinance-marts
title: "chore(dbt): retire the never-filled ordinance marts in favour of local_legislation"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: ecd3a5f62da54dc8e1c6a3b1654e73f2db5aa590
verdict: approve
---

# PR Review: chore(dbt): retire the never-filled ordinance marts in favour of local_legislation

## Summary

Automated review (#648) for PR #4113 on `chore/237-retire-ordinance-marts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/dbt_project.yml`
- `dbt_project/models/marts/_schema_ordinances.yml`
- `dbt_project/models/marts/ordinance_amendments.sql`
- `dbt_project/models/marts/ordinances.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/ordinances/_schema_stg_ordinances.yml`
- `dbt_project/models/staging/ordinances/stg_ordinance_amendments.sql`
- `dbt_project/models/staging/ordinances/stg_ordinances.sql`
- `dbt_project/seeds/ordinance_status_map.csv`
- `packages/hosting/tests/test_protected_after_drop_tags_1825.py`
- `tests/test_ordinance_schema.py`
- `web_docs/docs/development/bronze-rebuild-plan-2026-11-30.md`
- `web_docs/docs/development/ordinance-schema.md`

## CI Status

See the PR checks on `ecd3a5f62da5`.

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
