---
pr: 5653
branch: fix/5529-policy-question-address-filter
title: "fix(privacy): policy question rows no longer show an address the headline hides"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: 8c168ef3ce271e25f486e4c2a14fdbbc4d4ae7e1
verdict: approve
---

# PR Review: fix(privacy): policy question rows no longer show an address the headline hides

## Summary

Automated review (#648) for PR #5653 on `fix/5529-policy-question-address-filter`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/privacy_redaction.py`
- `api/reel_map_rules.py`
- `api/routes/policy_questions.py`
- `tests/test_api_policy_questions.py`
- `tests/test_api_reel_map_5525.py`
- `web_docs/docs/development/decision-place-and-company.md`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `8c168ef3ce27`.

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
