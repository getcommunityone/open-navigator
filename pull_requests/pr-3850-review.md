---
pr: 3850
branch: feat/3129-unemployment-help-api
title: "feat(api): unemployment claim link and phone by state for the jobs map"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: b0ed6b5fff139085277d5a7ca9930617cb664a16
verdict: approve
---

# PR Review: feat(api): unemployment claim link and phone by state for the jobs map

## Summary

Automated review (#648) for PR #3850 on `feat/3129-unemployment-help-api`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/jobs_unemployment.py`
- `tests/test_api_jobs_unemployment_help_3129.py`
- `web_docs/docs/data-sources/job-resources.md`

## CI Status

See the PR checks on `b0ed6b5fff13`.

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
