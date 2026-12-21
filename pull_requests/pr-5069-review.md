---
pr: 5069
branch: fix/5062-discover-offload-packages
title: "fix(infra): move Discover offload helper into packages and drop the broken container (#5062)"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: github-actions
head_sha: 7431fc5a0c31b98dfa31f9a3ded02d46625bf1a9
verdict: approve
---

# PR Review: fix(infra): move Discover offload helper into packages and drop the broken container (#5062)

## Summary

Automated review (#648) for PR #5069 on `fix/5062-discover-offload-packages`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `Dockerfile.discover-worker`
- `packages/scrapers/src/scrapers/youtube/discover_offload.py`
- `packages/scrapers/tests/test_discover_offload_run_5062.py`
- `scripts/run_discover_offload_azure.sh`
- `web_docs/docs/development/discover-site-offload.md`

## CI Status

See the PR checks on `7431fc5a0c31`.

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
