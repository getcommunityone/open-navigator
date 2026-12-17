---
pr: 4410
branch: fix/4409-nonprofit-page-links
title: "fix(nonprofits): link each nonprofit found to its page here, where giving starts"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: f4cc820bfa38f61a4469fa38103992b565833d58
verdict: approve
---

# PR Review: fix(nonprofits): link each nonprofit found to its page here, where giving starts

## Summary

Automated review (#648) for PR #4410 on `fix/4409-nonprofit-page-links`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/organizations.py`
- `tests/test_nonprofit_org_pages_4409.py`
- `web_app/src/pages/Nonprofits.test.tsx`
- `web_app/src/pages/Nonprofits.tsx`
- `web_docs/docs/development/site-map.md`

## CI Status

See the PR checks on `f4cc820bfa38`.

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
