---
pr: 5995
branch: fix/5911-open-publica-single-redaction
title: "fix(privacy): an Open Publica transcript is filtered once with all we know of its place"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: ee0e937ece28a0ff474061f4b67dbf5e24b98de4
verdict: approve
---

# PR Review: fix(privacy): an Open Publica transcript is filtered once with all we know of its place

## Summary

Automated review (#648) for PR #5995 on `fix/5911-open-publica-single-redaction`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/meetings.py`
- `api/routes/openpublica_meetings.py`
- `packages/core-lib/src/core_lib/privacy/served.py`
- `tests/test_api_openpublica_meeting_transcript_5801.py`
- `tests/test_api_openpublica_transcript_once_5911.py`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `ee0e937ece28`.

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
