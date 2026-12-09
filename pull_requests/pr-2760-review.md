---
pr: 2760
branch: feat/2759-mapping-quality-towns
title: "feat(data-explorer): website matching quality counts towns and real governments only"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 69af1489d604bc7d3a162b92d84ec3918948b546
verdict: approve
---

# PR Review: feat(data-explorer): website matching quality counts towns and real governments only

## Summary

Automated review (#648) for PR #2760 on `feat/2759-mapping-quality-towns`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.claude/commands/nightly-crawl.md`
- `api/routes/jurisdiction_mapping.py`
- `dbt_project/contracts/jurisdiction_mapping_analysis.odcs.yaml`
- `dbt_project/macros/jurisdiction_mapping_primary_from_source_columns.sql`
- `dbt_project/models/marts/_schema_gold_primary_keys.yml`
- `dbt_project/models/marts/dq_jurisdiction_mapping_summary.sql`
- `dbt_project/models/marts/dq_jurisdiction_mapping_summary_by_acs_income_level.sql`
- `dbt_project/models/marts/dq_jurisdiction_mapping_summary_by_acs_population_tier.sql`
- `dbt_project/models/marts/dq_jurisdiction_mapping_summary_municipality_places.sql`
- `dbt_project/models/marts/jurisdiction_mapping_analysis.sql`
- `dbt_project/models/marts/jurisdiction_mapping_analysis_sources.sql`
- `packages/ingestion/src/ingestion/jurisdictions/mapping/export_quality_json.py`
- `packages/ingestion/src/ingestion/jurisdictions/mapping/queries.py`
- `packages/ingestion/src/ingestion/jurisdictions/mapping/youtube_channel_diagnostics.py`
- `tests/test_jurisdiction_mapping_queries.py`
- `web_app/src/pages/jurisdiction-quality/EntityQualityDashboard.test.tsx`
- `web_app/src/pages/jurisdiction-quality/EntityQualityDashboard.tsx`
- `web_docs/docs/data-sources/jurisdiction-website-matching.md`

## CI Status

See the PR checks on `69af1489d604`.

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
