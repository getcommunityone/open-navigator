---
pr: 3753
branch: ci/3699-no-apply-on-push
title: "ci(azure): a merge never rolls out infrastructure; infra PRs no longer wait for the owner"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 2210d8a8e410f49b7f86bf01518e1881bce185fa
verdict: approve
---

# PR Review: ci(azure): a merge never rolls out infrastructure; infra PRs no longer wait for the owner

## Summary

Automated review (#648) for PR #3753 on `ci/3699-no-apply-on-push`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.github/workflows/azure-subscriptions.yml`
- `AGENTS.md`
- `infra/azure/README.md`
- `tests/test_azure_workflow_no_apply_on_merge_3699.py`
- `web_docs/docs/deployment/azure-subscriptions-setup.md`
- `web_docs/docs/for-students.md`

## CI Status

See the PR checks on `2210d8a8e410`.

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
