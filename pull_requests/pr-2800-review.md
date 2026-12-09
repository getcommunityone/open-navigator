---
pr: 2800
branch: fix/2794-repack-lookup-batches
title: "fix(ingestion): repack lookup batches so Google links stay full"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 2191f2c1749da306180e1e0714f9d78803e5c3d6
verdict: approve
---

# PR Review: fix(ingestion): repack lookup batches so Google links stay full

## Summary

Automated review (#648) for PR #2800 on `fix/2794-repack-lookup-batches`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/website_lookup.py`
- `packages/ingestion/src/ingestion/website_lookup/store.py`
- `packages/ingestion/tests/test_website_lookup.py`
- `tests/test_api_website_lookup.py`

## CI Status

See the PR checks on `2191f2c1749d`.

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
