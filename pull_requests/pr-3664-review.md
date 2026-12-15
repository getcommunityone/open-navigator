---
pr: 3664
branch: fix/3082-review-name-cut-shapes
title: "fix(llm): handle rarer opening name shapes, heard-name normalisation, and stock phrases in pass2_review"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: fc6385eebb09ef57b0a5b3241bb9fc65398848c9
verdict: approve
---

# PR Review: fix(llm): handle rarer opening name shapes, heard-name normalisation, and stock phrases in pass2_review

## Summary

Automated review (#648) for PR #3664 on `fix/3082-review-name-cut-shapes`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/gemini/pass2_review.py`
- `packages/llm/src/llm/gemini/tests/test_pass2_review.py`
- `pull_requests/pr-3664-review.md`

## CI Status

See the PR checks on `fc6385eebb09`.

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
