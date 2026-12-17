---
pr: 4097
branch: feat/1064-serve-hide-remove
title: "feat(api): serve an approved hide or remove on data center quotes"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 8023c944cb4ede25f64bfc2c6b278ac3688ea64f
verdict: approve
---

# PR Review: feat(api): serve an approved hide or remove on data center quotes

## Summary

Automated review (#648) for PR #4097 on `feat/1064-serve-hide-remove`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_centers.py`
- `api/routes/speaker_claims.py`
- `tests/test_api_data_center_positions.py`
- `tests/test_speaker_claim_serving_1064.py`
- `web_docs/docs/development/people-claim-and-privacy.md`

## CI Status

See the PR checks on `8023c944cb4e`.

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
