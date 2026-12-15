---
pr: 3632
branch: chore/3627-services-prevent-destroy
title: "chore(infra): prevent_destroy on the launch services that hold data or a verified domain"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 65699854ed79633a4abbc1c41b50dc3cb296739e
verdict: approve
---

# PR Review: chore(infra): prevent_destroy on the launch services that hold data or a verified domain

## Summary

Automated review (#648) for PR #3632 on `chore/3627-services-prevent-destroy`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `infra/azure/services/main.tf`

## CI Status

See the PR checks on `65699854ed79`.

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
