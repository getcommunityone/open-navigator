---
pr: 5353
branch: fix/5339-atlanta-archive-date-tz
title: "fix(ingestion): convert non-midnight UTC archive.org timestamps to US Eastern"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: github-actions
head_sha: 087c80b114307e4f524900e68037c496d9103c62
verdict: approve
---

# PR Review: fix(ingestion): convert non-midnight UTC archive.org timestamps to US Eastern

## Summary

Automated review (#648) for PR #5353 on `fix/5339-atlanta-archive-date-tz`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/internet_archive/catalog.py`
- `packages/ingestion/tests/test_internet_archive_catalog_4740.py`

## CI Status

See the PR checks on `087c80b11430`.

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
