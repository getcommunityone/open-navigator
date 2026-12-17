---
pr: 4348
branch: feat/4344-job-alerts
title: "feat(ops): alert the admin when a long job stalls, crashes or ends, or a disk is low"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 0805e08af2e92c1c02916fff87ef6a4ef096bae2
verdict: request-changes
---

# PR Review: feat(ops): alert the admin when a long job stalls, crashes or ends, or a disk is low

## Summary

Automated review (#648) for PR #4348 on `feat/4344-job-alerts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/core-lib/src/core_lib/job_watch.py`
- `packages/core-lib/systemd/job-watch.service`
- `packages/core-lib/systemd/job-watch.timer`
- `packages/core-lib/tests/test_job_watch_4344.py`
- `web_docs/docs/development/job-alerts.md`

## CI Status

See the PR checks on `0805e08af2e9`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: **findings**
- Fabricated data / personal / destructive: see findings

## Strengths

- (blocked on scan findings below)

## Findings

### 🔴 Blocking (Critical)

- Possible secret or credential pattern matched: `(?i)postgres(ql)?://[^:\s]+:[^@\s]+@…`

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**request-changes**
