---
pr: 2502
branch: feat/2500-localview-dataverse
title: "feat(localview): load LocalView v27 meetings and captions from Harvard Dataverse"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 3bd989585b6e086e30910eafa91822343682a915
verdict: approve
---

# PR Review: feat(localview): load LocalView v27 meetings and captions from Harvard Dataverse

## Summary

Automated review (#648) for PR #2502 on `feat/2500-localview-dataverse`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/localview/dataverse.py`
- `packages/ingestion/tests/test_localview_dataverse.py`
- `web_docs/docs/data-sources/citations.md`

## CI Status

See the PR checks on `3bd989585b6e`.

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
