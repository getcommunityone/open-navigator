---
pr: 2188
branch: feat/2181-cocalliance-conferences
title: "feat(conferences): ingest CoC Alliance homelessness conferences daily and map them"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: ed15d743db7bf80a29046eb4dfa635df3f691b64
verdict: approve
---

# PR Review: feat(conferences): ingest CoC Alliance homelessness conferences daily and map them

## Summary

Automated review (#648) for PR #2188 on `feat/2181-cocalliance-conferences`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.claude/commands/nightly-crawl.md`
- `dbt_project/contracts/conference.odcs.yaml`
- `dbt_project/contracts/conference_topic_link.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/conference_city_key.sql`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_conference.yml`
- `dbt_project/models/marts/conference.sql`
- `dbt_project/models/marts/conference_topic_link.sql`
- `dbt_project/models/staging/_schema_stg_cocalliance.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_cocalliance__conference.sql`
- `packages/ingestion/src/ingestion/conferences/__init__.py`
- `packages/ingestion/src/ingestion/conferences/cocalliance.py`
- `packages/ingestion/tests/fixtures/conferences/cocalliance.html`
- `packages/ingestion/tests/test_cocalliance_conferences.py`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/development/conferences-cocalliance.md`

## CI Status

See the PR checks on `ed15d743db7b`.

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
