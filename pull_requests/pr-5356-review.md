---
pr: 5356
branch: docs/5355-update-the-dev-site-wording
title: "docs(agents): putting something on the dev site is an update, not shipping"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: github-actions
head_sha: 45bf6636d2a3a0a555ccb6d8b053331709b729dc
verdict: approve
---

# PR Review: docs(agents): putting something on the dev site is an update, not shipping

## Summary

Automated review (#648) for PR #5356 on `docs/5355-update-the-dev-site-wording`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.github/workflows/dev-site-ship.yml`
- `AGENTS.md`
- `Makefile`
- `infra/azure/services/dev_site.tf`
- `packages/hosting/src/hosting/azure/dev_site.py`
- `packages/hosting/tests/test_dev_site_3843.py`
- `packages/hosting/tests/test_dev_site_ship_4177.py`
- `web_docs/docs/development/azure-services.md`

## CI Status

See the PR checks on `45bf6636d2a3`.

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
