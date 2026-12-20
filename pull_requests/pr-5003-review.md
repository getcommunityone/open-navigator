---
pr: 5003
branch: chore/619-wrap-contracted-models
title: "chore(dbt): wrap meeting_document and civic_jurisdiction as contracted dbt models (#619)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: 31d4d725761dd0c3240c1b781e05e799efd2d487
verdict: approve
---

# PR Review: chore(dbt): wrap meeting_document and civic_jurisdiction as contracted dbt models (#619)

## Summary

Automated review (#648) for PR #5003 on `chore/619-wrap-contracted-models`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/civic_jurisdiction.odcs.yaml`
- `dbt_project/contracts/meeting_document.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/bootstrap_loader_bronze.sql`
- `dbt_project/models/marts/_schema_civic_jurisdiction.yml`
- `dbt_project/models/marts/_schema_meeting_document.yml`
- `dbt_project/models/marts/civic_jurisdiction.sql`
- `dbt_project/models/marts/meeting_document.sql`
- `dbt_project/models/staging/_staging.yml`
- `packages/datamodels/tests/test_odcs.py`
- `packages/llm/src/llm/gemini/meeting_document_enrichment.py`
- `packages/llm/tests/test_meeting_document_bronze_load_619.py`
- `web_docs/docs/development/data-contracts.md`

## CI Status

See the PR checks on `31d4d725761d`.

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
