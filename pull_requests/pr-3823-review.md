---
pr: 3823
branch: feat/3240-obituary-privacy-redact
title: "feat(privacy): obituary redaction rules for living people"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 0f9d6e5d5520c63381f7824615462f9750e51af3
verdict: approve
---

# PR Review: feat(privacy): obituary redaction rules for living people

## Summary

Automated review (#648) for PR #3823 on `feat/3240-obituary-privacy-redact`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/core-lib/src/core_lib/privacy/obituary.py`
- `packages/core-lib/tests/test_privacy_obituary.py`
- `web_docs/docs/development/obituary-privacy.md`

## CI Status

See the PR checks on `0f9d6e5d5520`.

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
