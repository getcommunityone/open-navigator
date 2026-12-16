---
pr: 3915
branch: feat/3241-partner-obituary-api
title: "feat(api): partner obituary submission API with an open-licence check"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: aa2439379a7c4a41a0160713108c2633454af2a5
verdict: approve
---

# PR Review: feat(api): partner obituary submission API with an open-licence check

## Summary

Automated review (#648) for PR #3915 on `feat/3241-partner-obituary-api`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/obituary_partners.py`
- `tests/test_api_partner_obituaries.py`
- `web_docs/docs/development/obituary-partner-api.md`

## CI Status

See the PR checks on `aa2439379a7c`.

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
