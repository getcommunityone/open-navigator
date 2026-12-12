---
pr: 3315
branch: fix/3305-json-nul
title: "fix(scrapers): drop NULs inside JSON values before the jsonb write (#3305)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 1cc49952566ae2f85cbd45b46173e3790a04e8b1
verdict: approve
---

# PR Review: fix(scrapers): drop NULs inside JSON values before the jsonb write (#3305)

## Summary

Automated review (#648) for PR #3315 on `fix/3305-json-nul`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/platforms/store.py`
- `packages/scrapers/tests/test_platforms.py`
- `pull_requests/pr-3315-review.md`

## CI Status

See the PR checks on `1cc49952566a`.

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
