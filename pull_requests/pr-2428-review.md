---
pr: 2428
branch: perf/1496-event-documents-incr
title: "perf(dbt): make event_documents incremental"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: a25db439e25fb3019798cab85fced8aa3b5583a9
verdict: approve
---

# PR Review: perf(dbt): make event_documents incremental

## Summary

Automated review (#648) for PR #2428 on `perf/1496-event-documents-incr`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/event_documents.odcs.yaml`
- `dbt_project/macros/event_documents_sync.sql`
- `dbt_project/models/intermediate/_schema_int_event_documents__source.yml`
- `dbt_project/models/intermediate/int_event_documents__meta.sql`
- `dbt_project/models/intermediate/int_event_documents__source.sql`
- `dbt_project/models/marts/_schema_event.yml`
- `dbt_project/models/marts/event_documents.sql`
- `web_docs/docs/development/incremental-nightly-build.md`

## CI Status

See the PR checks on `a25db439e25f`.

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
