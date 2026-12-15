---
pr: 3686
branch: ci/3685-terraform-version
title: "ci(azure): install Terraform ^1.9 to match required_version"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 210c5e61d88203b76e01fdc1b41071f01c88c78e
verdict: approve
---

# PR Review: ci(azure): install Terraform ^1.9 to match required_version

## Summary

Automated review (#648) for PR #3686 on `ci/3685-terraform-version`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.github/workflows/azure-subscriptions.yml`

## CI Status

See the PR checks on `210c5e61d882`.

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
