---
pr: 3156
branch: fix/3155-one-api-entry-point
title: "fix(api): one API entry point for the deploy and the API types (#3155)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (Claude Opus 5.5, /pr-review)
verdict: approve-with-nits
---

# PR Review: fix(api): one API entry point for the deploy and the API types (#3155)

## Summary

The API-types export (`scripts/frontend/export_openapi.py`) and `Dockerfile.app` now use `api.main:app`, the app the
hosted site (`.huggingface/supervisord.conf:19`) and the Databricks app (`apps/open-navigator-web/app.yaml:24`) run.
`api/app.py` is left as it is, because it has routes of its own that tests import. A new test runs the export and
fails if any path of `api.main.app` is missing from it, and checks that `Dockerfile.app` runs `api.main:app`.
`api.types.ts` is regenerated (+21,271/-5,848), and one type reference is updated for a schema the generator renamed.

## Scope of Change

The export script (one existing line and its docstring; no new file under `scripts/`), `Dockerfile.app`, `Makefile`,
`setup-local.sh`, CI comments, four docs pages, the new test, `api.types.ts` (generated) and `sitesTimeline.ts` (one
line).

## CI Status

Required checks were running at review time; merge waits for them. Agent run: 29 tests passed, and `tsc --noEmit` is
clean after the `TimelineYear` rename.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: none.
- Fabricated data: none.
- Personal data: none.
- Destructive data changes: none. No deploy is triggered.

## Verification (coordinator)

- No workflow in `.github/workflows/` builds or deploys `Dockerfile.app`, so merging changes no live service. The
  Docker Build Test check is not required.
- The frontend calls none of the routes only `api/app.py` has (`/api/workflow/*`, `/api/settings`,
  `/api/data/ingest/*`; grep of `web_app/src`), so pointing `Dockerfile.app` at `main` loses nothing the site uses.
- The generated types now cover the routes the site calls, which was the point of #3155.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

1. `api/app.py` now serves only tests, and `scripts/maintenance/test-app.py` and the CI import smoke check
   (`ci-build-test.yml:141`) still name it. Retiring `api/app.py`, or folding its own routes into `main`, is a separate
   cleanup.
2. The types diff is large, as expected from regeneration. The only hand-written change it forced is
   `sitesTimeline.ts`, where `TimelineYear` is now `api__routes__<module>__TimelineYear` because two modules define it.

## Verdict

**approve-with-nits**
