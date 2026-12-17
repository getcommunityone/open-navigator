---
pr: 4349
branch: fix/4346-false-stalled
title: "fix(batch-jobs): the page no longer calls running jobs stalled"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: c02663fe33cef1cdbb566b4d79656197717ad764
verdict: approve
---

# PR Review: fix(batch-jobs): the page no longer calls running jobs stalled

## Summary

Automated review (#648) for PR #4349 on `fix/4346-false-stalled`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/lib/launchVanished.test.ts`
- `web_app/src/lib/launchVanished.ts`
- `web_app/src/lib/pipelineHeader.test.ts`
- `web_app/src/lib/pipelineHeader.ts`
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_docs/docs/development/batch-jobs-discover.md`

## CI Status

See the PR checks on `c02663fe33ce`.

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
