---
pr: 2199
branch: feat/2190-openpublica-ingestion
title: "feat(ingestion): load Open Publica governments, meetings, summaries and transcripts"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 7681cb5c5a77db7be79be6c29f73e80f3fccd01c
verdict: approve
---

# PR Review: feat(ingestion): load Open Publica governments, meetings, summaries and transcripts

## Summary

Automated review (#648) for PR #2199 on `feat/2190-openpublica-ingestion`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/meeting_openpublica.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_meeting_openpublica.yml`
- `dbt_project/models/marts/meeting_openpublica.sql`
- `dbt_project/models/marts/openpublica_jurisdiction_crosswalk.sql`
- `dbt_project/models/staging/_schema_stg_openpublica.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_openpublica__governments.sql`
- `dbt_project/models/staging/stg_openpublica__meetings.sql`
- `packages/ingestion/src/ingestion/openpublica/__init__.py`
- `packages/ingestion/src/ingestion/openpublica/client.py`
- `packages/ingestion/src/ingestion/openpublica/load.py`
- `packages/ingestion/tests/test_openpublica_pipeline.py`
- `pull_requests/pr-2199-review.md`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/data-sources/openpublica.md`
- `web_docs/docs/development/data-contracts.md`

## CI Status

See the PR checks on `7681cb5c5a77`.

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
