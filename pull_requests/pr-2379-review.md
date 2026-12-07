---
pr: 2379
branch: feat/2357-public-service-link
title: "feat(help): public_service_link: official 311 and boat registration links, steps and fees"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 7dd0688ef9ef2b97837bc4f2dbec8c24c290d61b
verdict: approve
---

# PR Review: feat(help): public_service_link: official 311 and boat registration links, steps and fees

## Summary

Automated review (#648) for PR #2379 on `feat/2357-public-service-link`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/public_services.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/public_service_link.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_public_service_link.yml`
- `dbt_project/models/marts/public_service_link.sql`
- `dbt_project/seeds/_schema_public_service_link_curated.yml`
- `dbt_project/seeds/public_service_link_curated.csv`
- `tests/test_api_public_services.py`
- `web_docs/docs/data-sources/public-services.md`
- `web_docs/docs/development/help-agent-design.md`

## CI Status

See the PR checks on `7dd0688ef9ef`.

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
