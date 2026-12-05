---
pr: 2006
branch: fix/885-load-assign-questions
title: "fix(batch-jobs): attach new decisions to policy questions and rebuild question marts on Load"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 9e229683fe81dcb4f050f391c8515e79543e22d8
verdict: approve
---

# PR Review: fix(batch-jobs): attach new decisions to policy questions and rebuild question marts on Load

## Summary

Automated review (#648) for PR #2006 on `fix/885-load-assign-questions`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/deployments.py`
- `packages/hosting/src/hosting/deploy/run_deployment.py`
- `packages/llm/src/llm/policy_questions/assign_instances.py`
- `packages/llm/src/llm/policy_questions/db.py`
- `packages/llm/src/llm/policy_questions/embed_instances.py`
- `tests/test_deployments_groups_796.py`
- `tests/test_load_assign_questions_885.py`
- `tests/test_load_tab_steps_796.py`
- `web_app/src/components/DeploymentPanel.tsx`
- `web_app/src/components/StepResultPanel.tsx`
- `web_app/src/utils/stepCounts.test.ts`
- `web_app/src/utils/stepCounts.ts`
- `web_docs/docs/development/batch-load-tab.md`

## CI Status

See the PR checks on `9e229683fe81`.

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
