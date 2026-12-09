---
pr: 2912
branch: docs/2908-agile-navigator-design
title: "docs(development): agile_navigator, a private operations database for keys, data requests and donations"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 5f5515e213c526852352c88cb795e54864e5e5c5
verdict: request-changes
---

# PR Review: docs(development): agile_navigator, a private operations database for keys, data requests and donations

## Summary

Automated review (#648) for PR #2912 on `docs/2908-agile-navigator-design`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/pr-2912-review.md`
- `web_docs/docs/development/agile-navigator-credentials-plan.md`
- `web_docs/docs/development/agile-navigator.md`

## CI Status

See the PR checks on `5f5515e213c5`.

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
