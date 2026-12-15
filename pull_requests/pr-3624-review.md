---
pr: 3624
branch: fix/3613-azure-standard-names
title: "fix(infra): Azure launch services follow our naming standard, not a random suffix"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: a015838f73aa5313977587eebbf5ce1257cfdb42
verdict: approve
---

# PR Review: fix(infra): Azure launch services follow our naming standard, not a random suffix

## Summary

Automated review (#648) for PR #3624 on `fix/3613-azure-standard-names`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `infra/azure/services/README.md`
- `infra/azure/services/main.tf`
- `web_docs/docs/development/azure-services.md`

## CI Status

See the PR checks on `a015838f73aa`.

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
