---
pr: 5068
branch: fix/5067-topic-nightly-stale-meta
title: "fix(dbt): build the transcript list in the topic nightly and drop impossible platform dates"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: github-actions
head_sha: 8cecb2400fb85a3e420ae9a8dec13915e72b2877
verdict: approve
---

# PR Review: fix(dbt): build the transcript list in the topic nightly and drop impossible platform dates

## Summary

Automated review (#648) for PR #5068 on `fix/5067-topic-nightly-stale-meta`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_schema_int_event_documents__source.yml`
- `dbt_project/models/intermediate/int_event_documents__source.sql`
- `dbt_project/selectors.yml`
- `packages/hosting/tests/test_nightly_meetings_4523.py`
- `web_docs/docs/development/incremental-nightly-build.md`

## CI Status

See the PR checks on `8cecb2400fb8`.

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
