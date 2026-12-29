---
pr: 5401
branch: feat/2549-health-care-access-rescue
title: "feat(health): county health care access index loaders, staging, and mart (#2549)"
author: owner
reviewed_at: 2026-12-26
reviewer: antigravity
verdict: approve-with-nits
---

# PR Review: feat(health): county health care access index loaders, staging, and mart (#2549)

## Summary
Rescues the un-PR'd `#2549` loaders, staging models, mart, contracts, tests, and data-source documentation from local commit `bd5e45456` onto `origin/main` (`fba929e45`). Resolves three append conflicts cleanly (`open-navigator-public-api.odps.yaml`, `publish_public_serving.sql`, `_staging.yml`) and keeps `county_health_care_access.odcs.yaml` current via `models.odcs --write --dbt-dir`.

- **Loaders:** CMS NPPES dentists (`practice` location only, no mailing/home addresses or individual names), SAMHSA FindTreatment.gov facilities (facilities only), and HIFLD duplicate `ID` disambiguation fix.
- **Mart:** `county_health_care_access` (PK `county_fips`, FK `jurisdictions`, per-100k rates, 0–100 mean percentile rank; missing source stays `NULL`, never `0`).

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. API route `GET /api/health-care-access`, map layer, and running the live NPPES/SAMHSA loaders remain for follow-up PRs/owner runs (`Refs #2549, #2354`).

## Verification
- `python -m models.odcs --check --dbt-dir "$PWD/dbt_project"` → `239 ODCS v3.1.0 contracts and their ODPS v1.0.0 data products are current and valid`.
- `pytest -q packages/ingestion/tests/test_hifld_locations_pipeline.py packages/ingestion/tests/test_nppes_samhsa_parsing.py` → `16 passed`.
- `ruff check --select F,E9 ...` → `All checks passed!`.
- `dbt compile --profiles-dir ... --select county_health_care_access stg_hifld__hospital stg_nppes__dentist stg_samhsa__treatment_facility stg_zip_primary_county` → exit `0`.
- GitHub Actions checks pending at review commit time.

## Scans
- Secrets: clean.
- Privacy / personal data: clean (practice locations and facilities only; no mailing/home addresses or individual dentist names kept).
- Fabricated data / nonprofit neutrality: clean (missing source stays `NULL`, never `0`).

## Verdict
approve-with-nits.
