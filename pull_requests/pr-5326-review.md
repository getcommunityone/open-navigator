---
pr: 5326
branch: fix/5304-browse-causes-place-scope
title: "fix(web_app): show labelled nationwide causes when place has none"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: github-actions
head_sha: cc24005aef534badc180c2680cb2b91b702b831f
verdict: approve
---

# PR Review: fix(web_app): show labelled nationwide causes when place has none

## Summary

Automated review (#648) for PR #5326 on `fix/5304-browse-causes-place-scope`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `tests/db/test_layout_step_1_bugs_5243.py`
- `tests/test_api_trending.py`
- `web_app/src/pages/BrowseCauses.test.tsx`
- `web_app/src/pages/BrowseCauses.tsx`

## CI Status

See the PR checks on `cc24005aef53`.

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
