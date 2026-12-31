---
pr: 5878
branch: fix/5869-street-crashes-by-place
title: "fix(traffic-safety): a town's deadly crashes are counted by where they happened (#5869)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 2f860c1a3b16cb57f806beac787aaf028f96e312
verdict: approve
---

# PR Review: fix(traffic-safety): a town's deadly crashes are counted by where they happened (#5869)

## Summary

Automated review (#648) for PR #5878 on `fix/5869-street-crashes-by-place`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/deadly_crash_points.py`
- `tests/test_api_deadly_crash_points.py`
- `web_app/src/utils/aroundYou.ts`
- `web_docs/docs/development/deadly-crashes-layer.md`

## CI Status

See the PR checks on `2f860c1a3b16`.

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
