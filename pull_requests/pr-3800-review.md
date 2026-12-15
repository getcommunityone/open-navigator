---
pr: 3800
branch: fix/1189-hf-deploy-workflow-local-only
title: "fix(deploy): HF deploy workflow stops unless deploying without maps on purpose"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 4cdd1f37b170cc0b6868f7391ff198948df7efaa
verdict: approve
---

# PR Review: fix(deploy): HF deploy workflow stops unless deploying without maps on purpose

## Summary

Automated review (#648) for PR #3800 on `fix/1189-hf-deploy-workflow-local-only`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.github/workflows/deploy-huggingface.yml`
- `web_docs/docs/deployment/huggingface-spaces.md`

## CI Status

See the PR checks on `4cdd1f37b170`.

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
