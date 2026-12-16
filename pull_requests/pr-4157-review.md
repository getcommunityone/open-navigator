---
pr: 4157
branch: fix/4146-quality-pages-admin-only
title: "feat(admin): data quality and story quality are for admins only"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: eba393d813552d6c50b6950fc51a7115f5a2ba77
verdict: approve-with-nits
---

# PR Review: feat(admin): data quality and story quality are for admins only

## Summary

Automated review (#648) for PR #4157 on `fix/4146-quality-pages-admin-only`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.huggingface/nginx.conf`
- `api/admin_only_files.py`
- `api/app.py`
- `api/main.py`
- `api/routes/jurisdiction_mapping.py`
- `api/static_cache.py`
- `apps/open-navigator-web/build.sh`
- `packages/hosting/scripts/huggingface/deploy-huggingface.sh`
- `packages/ingestion/src/ingestion/jurisdictions/mapping/__init__.py`
- `packages/ingestion/src/ingestion/jurisdictions/mapping/export_quality_json.py`
- `packages/ingestion/src/ingestion/jurisdictions/mapping/snapshot.py`
- `tests/test_quality_admin_only_4146.py`
- `tests/test_response_cache_allowlist_3540.py`
- `web_app/adminOnlyData.test.ts`
- `web_app/adminOnlyData.ts`
- `web_app/src/App.tsx`
- `web_app/src/api/jurisdictionMappingMissingYoutube.ts`
- `web_app/src/api/jurisdictionMappingSnapshot.ts`
- `web_app/src/api/jurisdictionMappingUnmapped.ts`
- `web_app/src/api/jurisdictionMappingYoutubeDiagnostics.ts`
- `web_app/src/components/AdminLayout.test.tsx`
- `web_app/src/components/AdminLayout.tsx`
- `web_app/src/components/DataExplorerLayout.tsx`
- `web_app/src/components/KeepQueryRedirect.tsx`
- `web_app/src/data/exploreActionPhases.ts`
- `web_app/src/data/seo/routes.json`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/JurisdictionMappingQualityPage.tsx`
- `web_app/src/pages/Settings.tsx`
- `web_app/src/pages/jurisdiction-quality/EntityQualityDashboard.tsx`
- `web_app/src/pages/jurisdiction-quality/StateYoutubeCategorySection.tsx`
- `web_app/src/utils/adminPaths.ts`
- `web_app/src/utils/dataExplorerPaths.ts`
- `web_app/src/utils/docsLinks.ts`
- `web_app/src/utils/qualityPagesAdminOnly.test.tsx`
- `web_app/tsconfig.node.json`
- `web_app/vite.config.ts`
- `web_docs/docs/data-sources/jurisdiction-website-matching.md`
- `web_docs/docs/deployment/huggingface-spaces.md`
- `web_docs/docs/development/code-walkthrough.md`
- …and 3 more

## CI Status

See the PR checks on `eba393d81355`.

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

**approve-with-nits**
