---
pr: 5571
branch: fix/5570-names-that-end-like-words
title: "fix(privacy): residents called Kelly, Emily, Jared or Fred, and zoning applicants, are shown as First L. (#5570)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: 90a9dfd3dd928f61d52e88a06fd074fa99332d86
verdict: request-changes
---

# PR Review: fix(privacy): residents called Kelly, Emily, Jared or Fred, and zoning applicants, are shown as First L. (#5570)

## Summary

Automated review (#648) for PR #5571 on `fix/5570-names-that-end-like-words`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/core-lib/src/core_lib/privacy/_ordinary_words_data.py`
- `packages/core-lib/src/core_lib/privacy/names.py`
- `packages/core-lib/src/core_lib/privacy/ordinary_words.py`
- `packages/core-lib/tests/test_privacy_names_like_words_5570.py`
- `pull_requests/pr-5571-review.md`
- `tests/test_redact_person_names_macro_4617.py`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `90a9dfd3dd92`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: **findings**
- Fabricated data / personal / destructive: see findings

## Strengths

- (blocked on scan findings below)

## Findings

### 🔴 Blocking (Critical)

- Possible secret or credential pattern matched: `(?i)postgres(ql)?://[^:\s]+:[^@\s]+@…`

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**request-changes**
