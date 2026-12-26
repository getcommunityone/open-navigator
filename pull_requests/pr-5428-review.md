---
pr: 5428
branch: fix/5419-redact-place-decisions
title: "fix(privacy): redact private applicants and home addresses in decided items"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: 4b8bf049c94348bb568fd83c60a7a01f94d26198
verdict: approve
---

# PR Review: fix(privacy): redact private applicants and home addresses in decided items

## Summary

Automated review (#648) for PR #5428 on `fix/5419-redact-place-decisions`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/privacy_redaction.py`
- `api/routes/place_decisions.py`
- `tests/test_api_place_decisions.py`
- `web_docs/docs/development/place-decided-items.md`

## CI Status

See the PR checks on `4b8bf049c943`.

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
