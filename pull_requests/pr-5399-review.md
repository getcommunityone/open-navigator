---
pr: 5399
branch: fix/1076-organization-profile-rescue
title: "fix(api): serve organization_profile projection for linked company_grant orgs (#1076)"
author: owner
reviewed_at: 2026-12-26
reviewer: antigravity
verdict: approve-with-nits
---

# PR Review: fix(api): serve organization_profile projection for linked company_grant orgs (#1076)

## Summary
Rescues the clean `#1076` implementation onto `origin/main` (`d9eabacde`). Adds a small identity-only `organization_profile` mart (`master_org_id` PK, FK to `mdm_organization`, no dollar figures) for organizations referenced by `company_grant`, wires it into ODCS/ODPS, `publish_public_serving.sql`, and `CIVIC_SERVING` in `sync_public_to_neon.py`, updates `api/routes/organizations.py` to fall back to it when `mdm_organization` is absent, and adds tests + docs.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. Serving `organization_profile` on hosted Neon/Lakebase requires the owner's next dbt build + publish run; until then `api/routes/organizations.py` safely checks `_table_exists(conn, "organization_profile")`.

## Verification
- `pytest -q tests/test_api_organization_profile.py packages/hosting/tests/test_organization_profile_serving.py` → `7 passed`.
- `ruff check --select F,E9 api/routes/organizations.py tests/test_api_organization_profile.py packages/hosting/tests/test_organization_profile_serving.py` → `All checks passed!`.
- `dbt compile --profiles-dir ... --select organization_profile` → exit `0`.
- GitHub Actions checks pending at review commit time.

## Scans
- Secrets: clean.
- Privacy / personal data: clean (organization identity fields only; no personal data or dollar figures added).
- Fabricated data / nonprofit neutrality: clean.

## Verdict
approve-with-nits.
