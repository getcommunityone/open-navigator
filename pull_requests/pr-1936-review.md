---
pr: 1936
branch: fix/1625-remove-hardcoded-dsn
title: "fix(security): remove hardcoded local Postgres DSNs from api and packages"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 823e4e54c10ad42bcf68fa3ec370e29032d99c88
verdict: request-changes
---

# PR Review: fix(security): remove hardcoded local Postgres DSNs from api and packages

## Summary

Automated review (#648) for PR #1936 on `fix/1625-remove-hardcoded-dsn`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/cpi.py`
- `api/routes/stats.py`
- `api/routes/trending.py`
- `packages/hosting/scripts/neon/migrations/029_create_bronze_jurisdictions_municipalities_league.sql`
- `packages/hosting/scripts/neon/run_jurisdiction_id_migration.sh`
- `packages/hosting/scripts/neon/setup_youtube_tables.sh`
- `packages/hosting/src/hosting/neon/README.md`
- `packages/hosting/src/hosting/neon/SETUP_YOUTUBE.md`
- `packages/hosting/src/hosting/neon/regenerate_bills_map.py`
- `packages/hosting/src/hosting/neon/stage_transcripts_to_analyze.py`
- `packages/hosting/src/hosting/neon/sync_bronze_tables.py`
- `packages/hosting/src/hosting/neon/sync_event_documents_to_neon.py`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/hosting/src/hosting/neon/sync_youtube_to_neon.py`
- `packages/hosting/tests/test_regenerate_bills_map.py`
- `packages/ingestion/src/ingestion/ballotpedia/measures.py`
- `packages/ingestion/src/ingestion/census/counties_jurisdictions.py`
- `packages/ingestion/src/ingestion/census/enrich_jurisdictions_county_fips.py`
- `packages/ingestion/src/ingestion/census/shapefiles.py`
- `packages/ingestion/src/ingestion/data_centers/community_events.py`
- `packages/ingestion/src/ingestion/data_centers/epoch_sites.py`
- `packages/ingestion/src/ingestion/data_centers/recording_candidates.py`
- `packages/ingestion/src/ingestion/data_gov/organizations.py`
- `packages/ingestion/src/ingestion/databricks/load_transcripts_to_uc.py`
- `packages/ingestion/src/ingestion/databricks/pull_analysis_from_uc.py`
- `packages/ingestion/src/ingestion/google_data_commons/bronze.py`
- `packages/ingestion/src/ingestion/grants_gov/bronze.py`
- `packages/ingestion/src/ingestion/gsa/domains.py`
- `packages/ingestion/src/ingestion/hud/zip_county.py`
- `packages/ingestion/src/ingestion/irs/bmf.py`
- `packages/ingestion/src/ingestion/jurisdiction_documents/bronze.py`
- `packages/ingestion/src/ingestion/jurisdictions/mapping/export_quality_json.py`
- `packages/ingestion/src/ingestion/jurisdictions/mapping/publish_hf.py`
- `packages/ingestion/src/ingestion/localbench/bronze.py`
- `packages/ingestion/src/ingestion/localview/channel_map.py`
- `packages/ingestion/src/ingestion/localview/events.py`
- `packages/ingestion/src/ingestion/mdm/db.py`
- `packages/ingestion/src/ingestion/nccs/bulk.py`
- `packages/ingestion/src/ingestion/nces/schools.py`
- …and 71 more

## CI Status

See the PR checks on `823e4e54c10a`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: **findings**
- Fabricated data / personal / destructive: see findings

## Strengths

- (blocked on scan findings below)

## Findings

### 🔴 Blocking (Critical)

- Possible secret or credential pattern matched: `(?i)postgres(ql)?://[^:\s]+:[^@\s]+@…`

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**request-changes**
