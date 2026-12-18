---
pr: 4560
branch: fix/4448-survey-keeps-sweeps
title: "fix(scrapers): a re-survey keeps every vendor sweep's portals, not only Municode's (#4448)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 49b0c880af6173c788a655176acd546d45b87e92
verdict: approve
---

# PR Review: fix(scrapers): a re-survey keeps every vendor sweep's portals, not only Municode's (#4448)

## Summary

Automated review (#648) for PR #4560 on `fix/4448-survey-keeps-sweeps`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/discovery/survey_meeting_sources.py`
- `packages/scrapers/tests/test_survey_meeting_sources.py`
- `web_docs/docs/development/vendor-portal-sweeps.md`

## CI Status

See the PR checks on `49b0c880af61`.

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
