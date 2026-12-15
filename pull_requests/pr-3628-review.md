---
pr: 3628
branch: chore/3627-cloud-guard
title: "chore(infra): only the owner changes cloud infrastructure; prevent_destroy on Databricks"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: b8ce893da0f322d380e34a5c6643567628b4ee86
verdict: approve
---

# PR Review: chore(infra): only the owner changes cloud infrastructure; prevent_destroy on Databricks

## Summary

Automated review (#648) for PR #3628 on `chore/3627-cloud-guard`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `AGENTS.md`
- `infra/azure/databricks.tf`

## CI Status

See the PR checks on `b8ce893da0f3`.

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
