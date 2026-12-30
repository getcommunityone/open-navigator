---
pr: 5759
branch: fix/5559-meeting-hides-address-everywhere
title: "fix(privacy): a meeting's page hides an address everywhere once one decision hides it"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: b9c332d25ac87eb3a6f515bca384df15bdbf94aa
verdict: approve
---

# PR Review: fix(privacy): a meeting's page hides an address everywhere once one decision hides it

## Summary

Automated review (#648) for PR #5759 on `fix/5559-meeting-hides-address-everywhere`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/privacy_redaction.py`
- `api/routes/meetings.py`
- `tests/test_api_meeting_address_everywhere_5559.py`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `b9c332d25ac8`.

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
