---
pr: 4178
branch: feat/4177-dev-site-ship-workflow
title: "feat(hosting): ship a branch to the dev site from GitHub, with no stored password"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: f35e37f6a582cdc0fb68ea4587342453824b81dd
verdict: approve
---

# PR Review: feat(hosting): ship a branch to the dev site from GitHub, with no stored password

## Summary

Automated review (#648) for PR #4178 on `feat/4177-dev-site-ship-workflow`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.github/workflows/dev-site-ship.yml`
- `infra/azure/outputs.tf`
- `infra/azure/services/dev_site_ship.tf`
- `infra/azure/services/outputs.tf`
- `packages/hosting/tests/test_dev_site_ship_4177.py`
- `web_docs/docs/development/azure-services.md`

## CI Status

See the PR checks on `f35e37f6a582`.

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
