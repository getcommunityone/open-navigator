---
pr: 3245
branch: fix/3235-data-request-images
title: "fix(data-requests): read only the leading table so follow-ups can carry images"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 6553538c2602445f0955b3f59a9e723856420f47
verdict: approve
---

# PR Review: fix(data-requests): read only the leading table so follow-ups can carry images

## Summary

Automated review (#648) for PR #3245 on `fix/3235-data-request-images`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_requests.py`
- `tests/test_api_data_requests.py`
- `web_docs/docs/development/data-requests.md`
- `web_docs/static/img/data-requests/vidnavigator/chart_credits.png`
- `web_docs/static/img/data-requests/vidnavigator/chart_votes.png`

## CI Status

See the PR checks on `6553538c2602`.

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
