---
pr: 5078
branch: fix/5077-jobs-checkout-slots
title: "fix(core-lib): start each scheduled job on the current main while another one runs"
author: jcbowyer
reviewed_at: 2026-12-22
reviewer: github-actions
head_sha: af4fa1ea66e742433d669382bbe388b64f9c62a5
verdict: approve
---

# PR Review: fix(core-lib): start each scheduled job on the current main while another one runs

## Summary

Automated review (#648) for PR #5078 on `fix/5077-jobs-checkout-slots`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/core-lib/src/core_lib/jobs_checkout.py`
- `packages/core-lib/src/core_lib/systemd_units.py`
- `packages/core-lib/systemd/coverage-report.service`
- `packages/core-lib/systemd/job-watch.service`
- `packages/core-lib/systemd/ntfy-daily-brief.service`
- `packages/core-lib/tests/test_jobs_checkout_run_5077.py`
- `packages/hosting/systemd/topic-nightly.service`
- `packages/ingestion/systemd/openpublica-nightly-dbt.service`
- `packages/ingestion/systemd/openpublica-nightly.service`
- `packages/llm/systemd/gemini-free-daily.service`
- `packages/llm/systemd/side-vote-score-nightly.service`
- `tests/test_speaker_names_step_4892.py`
- `web_docs/docs/development/start-all.md`

## CI Status

See the PR checks on `af4fa1ea66e7`.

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
