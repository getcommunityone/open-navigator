---
pr: 1583
branch: fix/1574-light-analysis-error-triage
title: "fix(llm): classify light analysis errors and preserve captions"
author: jcbowyer
reviewed_at: 2026-11-30
reviewer: github-actions
head_sha: 7867d81bc5250c8ceaeeaf1e0ff4d68f86a3a40d
verdict: approve
---

# PR Review: fix(llm): classify light analysis errors and preserve captions

## Summary

Automated review (#648) for PR #1583 on `fix/1574-light-analysis-error-triage`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/batch_jobs/failure_reasons.py`
- `api/routes/batch_jobs.py`
- `packages/llm/src/llm/claude/text_client.py`
- `packages/llm/src/llm/gemini/browser_policy_analysis.py`
- `packages/llm/src/llm/gemini/genai_text_client.py`
- `packages/llm/src/llm/gemini/meeting_transcript_policy.py`
- `packages/llm/src/llm/gemini/part1_chunking.py`
- `packages/llm/src/llm/gemini/part1_outcome.py`
- `packages/llm/src/llm/gemini/persist_policy_analysis_bronze.py`
- `packages/llm/src/llm/gemini/restamp_policy_outcomes.py`
- `packages/llm/tests/test_claude_light_analysis.py`
- `packages/llm/tests/test_light_analysis_errors_1574.py`
- `packages/llm/tests/test_part1_outcome_1574.py`
- `packages/llm/tests/test_restamp_policy_outcomes.py`
- `tests/test_failure_reasons_1553.py`
- `web_app/src/api/batchJobs.ts`
- `web_app/src/components/FailureGrid.tsx`
- `web_app/src/pages/BatchFailureReasonsPage.tsx`
- `web_docs/docs/development/light-analysis-error-triage.md`

## CI Status

See the PR checks on `7867d81bc525`.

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
