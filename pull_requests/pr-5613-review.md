---
pr: 5613
branch: fix/5610-name-order
title: "fix(privacy): residents in a decision's record are shown as First L., whichever way their name was written (#5610)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: ca18a00e69e94bc050edb261af01b4204eae2191
verdict: approve
---

# PR Review: fix(privacy): residents in a decision's record are shown as First L., whichever way their name was written (#5610)

## Summary

Automated review (#648) for PR #5613 on `fix/5610-name-order`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/decision_voices.py`
- `api/privacy_redaction.py`
- `api/routes/decision_people.py`
- `api/routes/decisions.py`
- `packages/core-lib/src/core_lib/privacy/_name_order_data.py`
- `packages/core-lib/src/core_lib/privacy/name_order.py`
- `packages/core-lib/src/core_lib/privacy/sensitive.py`
- `packages/core-lib/tests/test_privacy_name_order_5610.py`
- `packages/core-lib/tests/test_privacy_sensitive_5610.py`
- `tests/test_api_decision_people.py`
- `tests/test_decision_voices_5610.py`
- `tests/test_redact_speaker_slugs_4744.py`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `ca18a00e69e9`.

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
