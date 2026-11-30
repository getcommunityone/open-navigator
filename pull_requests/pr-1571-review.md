---
pr: 1571
branch: fix/1570-report-error-noise
title: "fix(llm): stop stamping report errors for reports that were never tried"
author: jcbowyer
reviewed_at: 2026-11-30
reviewer: github-actions
head_sha: 753bec29c7e700f4b3f8a521b11e563282a36ffd
verdict: approve
---

# PR Review: fix(llm): stop stamping report errors for reports that were never tried

## Summary

Automated review (#648) for PR #1571 on `fix/1570-report-error-noise`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/gemini/clear_report_error_noise.py`
- `packages/llm/src/llm/gemini/meeting_transcript_policy.py`
- `packages/llm/tests/test_report_event_noise.py`
- `web_docs/docs/development/batch-failure-reasons.md`

## CI Status

See the PR checks on `753bec29c7e7`.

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
