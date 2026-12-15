---
pr: 3698
branch: ci/3584-azure-plan-skip-without-oidc
title: "ci(azure): skip terraform plan/apply when the OIDC repo variables are unset"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 4b1c9a86bbbc7bebcbe0eaf21960944bdd6a4848
verdict: approve
---

# PR Review: ci(azure): skip terraform plan/apply when the OIDC repo variables are unset

## Summary

Automated review (#648) for PR #3698 on `ci/3584-azure-plan-skip-without-oidc`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.github/workflows/azure-subscriptions.yml`

## CI Status

See the PR checks on `4b1c9a86bbbc`.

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
