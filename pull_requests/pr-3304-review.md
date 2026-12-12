---
pr: 3304
branch: fix/3302-crawler-lone-surrogate
title: "fix(scrapers): portal crawl no longer stops on a lone Unicode surrogate (#3302)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: d08a90b735c4f4feb5878203c55dfe1df1f5f2b0
verdict: approve
---

# PR Review: fix(scrapers): portal crawl no longer stops on a lone Unicode surrogate (#3302)

## Summary

Automated review (#648) for PR #3304 on `fix/3302-crawler-lone-surrogate`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/platforms/store.py`
- `packages/scrapers/tests/test_platforms.py`

## CI Status

See the PR checks on `d08a90b735c4`.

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
