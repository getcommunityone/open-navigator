---
pr: 2230
branch: feat/2225-deflock-alpr-cameras
title: "feat(deflock): land DeFlock's license plate reader cameras as a dbt source"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 6f3e30477baf3fc2291cbc0de7925b9443e4246d
verdict: request-changes
---

# PR Review: feat(deflock): land DeFlock's license plate reader cameras as a dbt source

## Summary

Automated review (#648) for PR #2230 on `feat/2225-deflock-alpr-cameras`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/deflock/_schema_stg_deflock.yml`
- `dbt_project/models/staging/deflock/stg_deflock_alpr_camera.sql`
- `packages/ingestion/src/ingestion/deflock/__init__.py`
- `packages/ingestion/src/ingestion/deflock/cameras.py`
- `packages/ingestion/tests/test_deflock_cameras.py`
- `web_docs/docs/data-sources/deflock-alpr-cameras.md`

## CI Status

See the PR checks on `6f3e30477baf`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: **findings**
- Fabricated data / personal / destructive: see findings

## Strengths

- (blocked on scan findings below)

## Findings

### 🔴 Blocking (Critical)

- Possible secret or credential pattern matched: `(?i)postgres(ql)?://[^:\s]+:[^@\s]+@…`

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**request-changes**
