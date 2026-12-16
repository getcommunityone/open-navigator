---
pr: 3904
branch: feat/3843-azure-dev-site
title: "feat(hosting): run a dev copy of the public site in Azure Container Apps (#3843)"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: cb890ebe1abd721f5e5cf24212278791fa008ac3
verdict: request-changes
---

# PR Review: feat(hosting): run a dev copy of the public site in Azure Container Apps (#3843)

## Summary

Automated review (#648) for PR #3904 on `feat/3843-azure-dev-site`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.huggingface/start.sh`
- `Makefile`
- `infra/azure/outputs.tf`
- `infra/azure/services/dev_site.tf`
- `infra/azure/services/outputs.tf`
- `packages/hosting/src/hosting/azure/dev_site.py`
- `packages/hosting/tests/test_dev_site_3843.py`
- `web_docs/docs/development/azure-services.md`

## CI Status

See the PR checks on `cb890ebe1abd`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: **findings**
- Fabricated data / personal / destructive: see findings

## Strengths

- (blocked on scan findings below)

## Findings

### 🔴 Blocking (Critical)

- Possible secret or credential pattern matched: `(?i)(api[_-]?key|secret|password|token)\s*[=:]\s…`

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**request-changes**
