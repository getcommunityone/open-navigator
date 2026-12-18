---
pr: 4512
branch: ci/4510-trusted-author-check
title: "ci(github): block merging pull requests from outside authors without the owner's approval"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: a61a2d542ef037dd55a9fe3d97851c18588a14c2
verdict: approve
---

# PR Review: ci(github): block merging pull requests from outside authors without the owner's approval

## Summary

Automated review (#648) for PR #4512 on `ci/4510-trusted-author-check`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.github/scripts/author_trust.py`
- `.github/workflows/author-trust.yml`
- `AGENTS.md`
- `tests/test_author_trust_4510.py`
- `web_docs/docs/development/outside-contributions.md`

## CI Status

See the PR checks on `a61a2d542ef0`.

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
