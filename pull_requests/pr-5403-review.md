---
pr: 5403
branch: feat/2549-health-care-access-api
title: "feat(api): add GET /api/health-care-access endpoint (#2549)"
author: owner
reviewed_at: 2026-12-26
reviewer: antigravity
verdict: approve-with-nits
---

# PR Review: feat(api): add GET /api/health-care-access endpoint (#2549)

## Summary
Adds `GET /api/health-care-access?state=<ST>` (`api/routes/health_care_access.py`) reading `public.county_health_care_access` merged in `#5401`, registered in both `api/main.py` and `api/app.py`, with regenerated `web_app/src/lib/api.types.ts` (`+105/-0`), unit tests (`tests/test_api_health_care_access_2549.py`), and docs (`web_docs/docs/data-sources/health-care-access-index.md`).

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. The map layer and running the live NPPES/SAMHSA loaders remain on `#2549` (`Refs #2549`).

## Verification
- `pytest -q tests/test_api_health_care_access_2549.py tests/test_admin_db_dependency_4171.py` → `7 passed`.
- `ruff check api/routes/health_care_access.py tests/test_api_health_care_access_2549.py` → `All checks passed!`.
- `export_openapi.py` + `openapi-typescript` → `367 paths`, `api.types.ts` `+105/-0`.
- GitHub Actions checks pending at review commit time.

## Scans
- Secrets: clean.
- Privacy / personal data: clean (county aggregates only; no personal data).
- Fabricated data / nonprofit neutrality: clean (missing source stays `null`, never `0`).

## Verdict
approve-with-nits.
