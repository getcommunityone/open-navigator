---
pr: 3660
branch: perf/3646-event-docs-source-anti-join
title: "perf(dbt): plain NOT EXISTS in int_event_documents__source so the Open Publica filter is one anti-join"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 7870c0080a1eb3b0b2f262572e2c9058dfcc8a23
verdict: approve
---

# PR Review: perf(dbt): plain NOT EXISTS in int_event_documents__source so the Open Publica filter is one anti-join

## Summary

Automated review (#648) for PR #3660 on `perf/3646-event-docs-source-anti-join`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/int_event_documents__source.sql`

## CI Status

See the PR checks on `7870c0080a1e`.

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
