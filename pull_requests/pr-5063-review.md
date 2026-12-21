---
pr: 5063
branch: fix/5062-discover-offload-safe
title: "fix(infra): plan no Discover offload resource by default, and drop the script's automatic approval"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: github-actions
head_sha: b2b916ea1535de43353b4e1d4d88eeb41d99c672
verdict: approve
---

# PR Review: fix(infra): plan no Discover offload resource by default, and drop the script's automatic approval

## Summary

Automated review (#648) for PR #5063 on `fix/5062-discover-offload-safe`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `infra/azure/services/discover_offload.tf`
- `infra/azure/services/outputs.tf`
- `infra/azure/services/variables.tf`
- `scripts/run_discover_offload_azure.sh`
- `tests/test_azure_workflow_no_apply_on_merge_3699.py`
- `web_docs/docs/development/discover-site-offload.md`

## CI Status

See the PR checks on `b2b916ea1535`.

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
