---
pr: 2296
branch: feat/2295-openpublica-transcript-raw
title: "feat(openpublica): keep the full transcript response in bronze, speaker names and metadata included"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: f5b9c58bcf4f96bf2a5141071dda0fb3301f8725
verdict: approve
---

# PR Review: feat(openpublica): keep the full transcript response in bronze, speaker names and metadata included

## Summary

Automated review (#648) for PR #2296 on `feat/2295-openpublica-transcript-raw`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/openpublica/client.py`
- `packages/ingestion/src/ingestion/openpublica/load.py`
- `packages/ingestion/tests/test_openpublica_pipeline.py`
- `web_docs/docs/data-sources/openpublica.md`

## CI Status

See the PR checks on `f5b9c58bcf4f`.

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
