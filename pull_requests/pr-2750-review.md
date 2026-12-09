---
pr: 2750
branch: fix/2747-ny-gnis-match
title: "fix(dbt): match NY locality websites on GNIS id, and township anchors to townships"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: c54dc569471197a6ba703a3d9a7075fa5401dac0
verdict: approve
---

# PR Review: fix(dbt): match NY locality websites on GNIS id, and township anchors to townships

## Summary

Automated review (#648) for PR #2750 on `fix/2747-ny-gnis-match`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/int_state_directory_jurisdiction_url.sql`
- `packages/ingestion/src/ingestion/state_directories/alt_sources.py`
- `packages/ingestion/src/ingestion/state_directories/links.py`
- `packages/ingestion/src/ingestion/state_directories/names.py`
- `packages/ingestion/tests/test_state_directories_alt_sources.py`
- `packages/ingestion/tests/test_state_directories_links.py`
- `web_docs/docs/data-sources/usagov-state-local-directories.md`

## CI Status

See the PR checks on `c54dc5694711`.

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
