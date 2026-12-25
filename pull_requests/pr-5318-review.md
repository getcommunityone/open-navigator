---
pr: 5318
branch: fix/5314-speaker-transcripts-load
title: "fix(llm): speaker-labelled transcripts reach the database and the batch page"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: github-actions
head_sha: b00431e6b271076d9dee95a340e6005d0249d221
verdict: approve
---

# PR Review: fix(llm): speaker-labelled transcripts reach the database and the batch page

## Summary

Automated review (#648) for PR #5318 on `fix/5314-speaker-transcripts-load`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/batch_jobs.py`
- `packages/llm/src/llm/claude/load_pass2.py`
- `packages/llm/src/llm/gemini/free_daily.py`
- `packages/llm/tests/test_load_pass2_snap_waiting.py`
- `pull_requests/pr-5318-review.md`
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_docs/docs/development/batch-jobs-stage-counts.md`

## CI Status

See the PR checks on `b00431e6b271`.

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
