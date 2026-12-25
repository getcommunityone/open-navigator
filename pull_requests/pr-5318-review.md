---
pr: 5318
branch: fix/5314-speaker-transcripts-load
title: "fix(llm): speaker-labelled transcripts reach the database and the batch page"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: github-actions
head_sha: 1f74212768244768fd0a48df4e66420843f288da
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
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_docs/docs/development/batch-jobs-stage-counts.md`

## CI Status

See the PR checks on `1f7421276824`.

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
