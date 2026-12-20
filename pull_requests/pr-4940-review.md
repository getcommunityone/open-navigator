---
pr: 4940
branch: fix/4933-jobs-checkout
title: "fix(jobs): run the nightly timers from their own checkout of main"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: 48aed81f25b9e3109334740b233e92b09d030ce4
verdict: approve
---

# PR Review: fix(jobs): run the nightly timers from their own checkout of main

## Summary

Automated review (#648) for PR #4940 on `fix/4933-jobs-checkout`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/core-lib/src/core_lib/jobs_checkout.py`
- `packages/core-lib/src/core_lib/systemd_units.py`
- `packages/core-lib/systemd/coverage-report.service`
- `packages/core-lib/systemd/job-watch.service`
- `packages/core-lib/systemd/ntfy-daily-brief.service`
- `packages/core-lib/tests/test_jobs_checkout_4933.py`
- `packages/hosting/systemd/topic-nightly.service`
- `packages/ingestion/systemd/openpublica-nightly-dbt.service`
- `packages/ingestion/systemd/openpublica-nightly.service`
- `packages/llm/systemd/gemini-free-daily.service`
- `web_docs/docs/development/start-all.md`

## CI Status

See the PR checks on `48aed81f25b9`.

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
