---
pr: 3058
branch: fix/2993-dry-run-skips-llm-usage-load
title: "fix(batch-jobs): DRY_RUN=1 only counts the model-usage logs, never loads them"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: db9849c8f7ebb08374ab50b79516ace2343821af
verdict: approve
---

# PR Review: fix(batch-jobs): DRY_RUN=1 only counts the model-usage logs, never loads them

## Summary

Automated review (#648) for PR #3058 on `fix/2993-dry-run-skips-llm-usage-load`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/scripts/youtube_run_priority_states_last_n.sh`
- `tests/test_batch_job_dry_run_usage_2993.py`
- `web_docs/docs/development/llm-usage-tracking.md`

## CI Status

See the PR checks on `db9849c8f7eb`.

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
