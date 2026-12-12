---
pr: 3333
branch: docs/3296-docusaurus-warnings
title: "docs: repair 141 broken links in web_docs/docs (#3296)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: a76315ab30286f9fe9a22e4af43e8a5af4309718
verdict: approve-with-nits
---

# PR Review: docs: repair 141 broken links in web_docs/docs (#3296)

## Summary

Automated review (#648) for PR #3333 on `docs/3296-docusaurus-warnings`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_docs/docs/architecture.md`
- `web_docs/docs/case-studies/tuscaloosa-pipeline.md`
- `web_docs/docs/data-sources/census-acs.md`
- `web_docs/docs/data-sources/charity-navigator.md`
- `web_docs/docs/data-sources/form-990-xml.md`
- `web_docs/docs/data-sources/irs-bulk-data.md`
- `web_docs/docs/data-sources/jurisdiction-discovery.md`
- `web_docs/docs/data-sources/video-channels.md`
- `web_docs/docs/data-sources/video-url-sources.md`
- `web_docs/docs/dbt/conventions.md`
- `web_docs/docs/dbt/place-county-enrichment.md`
- `web_docs/docs/dbt/stats-pipeline.md`
- `web_docs/docs/dbt/zcta-enrichment.md`
- `web_docs/docs/deployment/build-protection.md`
- `web_docs/docs/deployment/build-verification.md`
- `web_docs/docs/deployment/d-drive-configuration.md`
- `web_docs/docs/deployment/databricks-migration.md`
- `web_docs/docs/deployment/localview-scraper.md`
- `web_docs/docs/deployment/oauth-providers-setup.md`
- `web_docs/docs/development/ai-model-merging.md`
- `web_docs/docs/development/api-logging-errors.md`
- `web_docs/docs/development/archive/enhancements.md`
- `web_docs/docs/development/archive/homepage-redesign.md`
- `web_docs/docs/development/archive/integration-status.md`
- `web_docs/docs/development/archive/intel-optimization.md`
- `web_docs/docs/development/archive/migration-v2.md`
- `web_docs/docs/development/archive/schema-migration-summary.md`
- `web_docs/docs/development/archive/search-update-summary.md`
- `web_docs/docs/development/archive/trending-causes-implementation.md`
- `web_docs/docs/development/database-setup.md`
- `web_docs/docs/development/release-history.md`
- `web_docs/docs/development/state-field-naming-standard.md`
- `web_docs/docs/development/trending-causes-by-geography.md`
- `web_docs/docs/for-advocates.md`
- `web_docs/docs/guides/contacts-contacts_officials.md`
- `web_docs/docs/guides/county-aggregation.md`
- `web_docs/docs/guides/enterprise-tech-integration.md`
- `web_docs/docs/guides/gold-table-pipeline.md`
- `web_docs/docs/guides/huggingface-datasets.md`
- `web_docs/docs/guides/huggingface-features.md`
- …and 15 more

## CI Status

See the PR checks on `a76315ab3028`.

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

## Coordinator review

Checked by the overnight coordinator (2026-12-12).

- Scope: 55 files under `web_docs/docs/`, 168 lines changed and 168 removed, link targets only; no route, slug or prose changes.
- Every GitHub `blob`/`tree` path the PR adds exists on main (checked each with `test -e`). Relative `.md` targets
  resolve: the after build has 0 "Markdown link couldn't be resolved" warnings (90 before) and 5 broken-link entries
  (146 before), all on `src/pages/index.tsx`, tracked in #3332.
- One doubled anchor (`README.md#quick-start#quick-start`) was fixed before the PR: "Start all services" now points to
  `development/start-all.md`.
- Nit (not fixed here): some link texts still show old file names, e.g. `[HUGGINGFACE_FILE_LIMITS.md](huggingface-limits.md)`;
  the destinations are right.

Verdict: **approve-with-nits**.
