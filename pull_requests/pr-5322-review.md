---
pr: 5322
branch: fix/5321-discover-24h-found-pct
title: "fix(batch-jobs): base Discover 24h percent change on channels found, not places searched"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: github-actions
head_sha: 67f3ce9ac8538a395b9028502a66fb7e4459cd09
verdict: approve
---

# PR Review: fix(batch-jobs): base Discover 24h percent change on channels found, not places searched

## Summary

Automated review (#648) for PR #5322 on `fix/5321-discover-24h-found-pct`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/batch/stageReporting.test.ts`
- `web_app/src/components/batch/stageReporting.ts`

## CI Status

See the PR checks on `67f3ce9ac853`.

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
