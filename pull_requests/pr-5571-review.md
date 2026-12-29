---
pr: 5571
branch: fix/5570-names-that-end-like-words
title: "fix(privacy): residents called Kelly, Emily, Jared or Fred, and zoning applicants, are shown as First L. (#5570)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: 664a5e0e4b47a91faf67238025d39ef6a43a1d0a
verdict: approve
---

# PR Review: fix(privacy): residents called Kelly, Emily, Jared or Fred, and zoning applicants, are shown as First L. (#5570)

## Summary

Automated review (#648) for PR #5571 on `fix/5570-names-that-end-like-words`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/redact_person_names.sql`
- `packages/core-lib/src/core_lib/privacy/_ordinary_words_data.py`
- `packages/core-lib/src/core_lib/privacy/names.py`
- `packages/core-lib/src/core_lib/privacy/ordinary_words.py`
- `packages/core-lib/tests/test_privacy_names_like_words_5570.py`
- `tests/test_redact_person_names_macro_4617.py`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `664a5e0e4b47`.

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
