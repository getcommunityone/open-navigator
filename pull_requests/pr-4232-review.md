---
pr: 4232
branch: feat/4206-openpublica-nightly
title: "feat(ingestion): pull new Open Publica meetings and transcripts every night"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 7032e559d8451c1575260c594f841afe9d42cf0a
verdict: approve
---

# PR Review: feat(ingestion): pull new Open Publica meetings and transcripts every night

## Summary

Automated review (#648) for PR #4232 on `feat/4206-openpublica-nightly`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/openpublica/load.py`
- `packages/ingestion/systemd/openpublica-nightly.service`
- `packages/ingestion/systemd/openpublica-nightly.timer`
- `packages/ingestion/tests/test_openpublica_pipeline.py`
- `web_docs/docs/data-sources/openpublica.md`

## CI Status

See the PR checks on `7032e559d845`.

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
