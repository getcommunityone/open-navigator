---
pr: 5546
branch: fix/5543-address-in-headline
title: "fix(privacy): a decision's headline no longer shows the home address its sentence hides"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: e9c1672a10b137c956e311722e4c677f73e9c0bb
verdict: approve
---

# PR Review: fix(privacy): a decision's headline no longer shows the home address its sentence hides

## Summary

Automated review (#648) for PR #5546 on `fix/5543-address-in-headline`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/privacy_redaction.py`
- `api/routes/search.py`
- `packages/core-lib/src/core_lib/privacy/__init__.py`
- `packages/core-lib/src/core_lib/privacy/names.py`
- `packages/core-lib/tests/test_privacy_names.py`
- `tests/test_privacy_redaction_api.py`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `e9c1672a10b1`.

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
