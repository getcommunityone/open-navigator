---
pr: 4628
branch: fix/4621-address-mask-keeps-words
title: "fix(privacy): keep the words after a masked street address"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: c8b38a5815c899963b51f292b0bcdb3f66816ad9
verdict: approve
---

# PR Review: fix(privacy): keep the words after a masked street address

## Summary

Automated review (#648) for PR #4628 on `fix/4621-address-mask-keeps-words`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/redact_person_names.sql`
- `packages/core-lib/src/core_lib/privacy/names.py`
- `packages/core-lib/tests/test_privacy_names.py`
- `tests/test_privacy_redaction_api.py`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `c8b38a5815c8`.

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
