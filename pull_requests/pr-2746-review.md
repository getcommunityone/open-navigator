---
pr: 2746
branch: feat/2739-alt-directory-sources
title: "feat(ingestion): local-government websites from NY, MN and ND official lists"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 3ff29e8afdca92f93db3c0b654b34dd855a129c7
verdict: approve
---

# PR Review: feat(ingestion): local-government websites from NY, MN and ND official lists

## Summary

Automated review (#648) for PR #2746 on `feat/2739-alt-directory-sources`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/state_directories/alt_sources.py`
- `packages/ingestion/tests/test_state_directories_alt_sources.py`
- `web_docs/docs/data-sources/usagov-state-local-directories.md`

## CI Status

See the PR checks on `3ff29e8afdca`.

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
