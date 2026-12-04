---
pr: 1749
branch: fix/1118-hf-repos-create
title: "fix(deploy): the HF deploy script creates the Space with `hf repos create`"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: 75fa8a08afde531431a27e206e7a0f3b952a1696
verdict: approve
---

# PR Review: fix(deploy): the HF deploy script creates the Space with `hf repos create`

## Summary

Automated review (#648) for PR #1749 on `fix/1118-hf-repos-create`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/hosting/scripts/huggingface/deploy-huggingface.sh`
- `packages/hosting/tests/test_deploy_hf_space_create_1118.py`
- `web_docs/docs/deployment/huggingface-spaces.md`

## CI Status

See the PR checks on `75fa8a08afde`.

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
