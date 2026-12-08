---
pr: 2521
branch: feat/2519-usagov-directories
title: "feat(ingestion): index and cite USAGov state and local government directories"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 0082f0547a5f4d7bced68c28e71a58033822f4e7
verdict: approve
---

# PR Review: feat(ingestion): index and cite USAGov state and local government directories

## Summary

Automated review (#648) for PR #2521 on `feat/2519-usagov-directories`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/usagov/__init__.py`
- `packages/ingestion/src/ingestion/usagov/directories.py`
- `packages/ingestion/tests/fixtures/usagov/local-governments.html`
- `packages/ingestion/tests/test_usagov_directories.py`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/data-sources/usagov-state-local-directories.md`

## CI Status

See the PR checks on `0082f0547a5f`.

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
