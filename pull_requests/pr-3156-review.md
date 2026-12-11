---
pr: 3156
branch: fix/3155-one-api-entry-point
title: "fix(api): one API entry point for the deploy and the API types (#3155)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 4a3998ac6a3a912a0aecd4abfaaedf4b11c32826
verdict: approve
---

# PR Review: fix(api): one API entry point for the deploy and the API types (#3155)

## Summary

Automated review (#648) for PR #3156 on `fix/3155-one-api-entry-point`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.github/workflows/ci-build-test.yml`
- `Dockerfile.app`
- `Makefile`
- `scripts/deployment/setup-local.sh`
- `scripts/frontend/export_openapi.py`
- `tests/test_api_export_entry_point.py`
- `web_app/src/api/sitesTimeline.ts`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/architecture.md`
- `web_docs/docs/deployment/databricks-apps.md`
- `web_docs/docs/deployment/docker-troubleshooting.md`
- `web_docs/docs/deployment/quickstart-databricks.md`

## CI Status

See the PR checks on `4a3998ac6a3a`.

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
