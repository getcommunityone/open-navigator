---
pr: 1869
branch: fix/1627-safe-db-target-url
title: "fix(core-lib): stop DB writers from falling back to prod Neon when dev is unset"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 360964d2092b7dbd529a700669e2fc1389814e86
verdict: request-changes
---

# PR Review: fix(core-lib): stop DB writers from falling back to prod Neon when dev is unset

## Summary

Automated review (#648) for PR #1869 on `fix/1627-safe-db-target-url`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/accessibility/src/accessibility/export_urls.py`
- `packages/accessibility/src/accessibility/persist_lighthouse_results.py`
- `packages/accessibility/src/accessibility/persist_results.py`
- `packages/accessibility/src/accessibility/persist_verapdf_results.py`
- `packages/core-lib/src/core_lib/db/__init__.py`
- `packages/core-lib/src/core_lib/db/target_url.py`
- `packages/core-lib/tests/test_target_url.py`
- `packages/hosting/src/hosting/neon/README.md`
- `packages/hosting/src/hosting/neon/ensure_bronze_jurisdictions_cloud.py`
- `packages/ingestion/src/ingestion/argkp/load.py`
- `packages/ingestion/src/ingestion/census/load_tiger_funcstat.py`
- `packages/ingestion/src/ingestion/youtube/promote_to_c1_event.py`
- `packages/scrapers/src/scrapers/naco/README.md`
- `packages/scrapers/src/scrapers/parcels/batch_state_parcels.py`
- `packages/scrapers/src/scrapers/wikidata/materialize_bronze_jurisdictions_wikidata_tables.py`
- `packages/scrapers/src/scrapers/youtube/has_transcript_flag.py`
- `packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py`
- `packages/scrapers/src/scrapers/youtube/load_youtube_channels_bronze.py`
- `packages/scrapers/src/scrapers/youtube/load_youtube_events_to_postgres.py`
- `packages/scrapers/src/scrapers/youtube/sync_bronze_youtube_from_localview.py`
- `pull_requests/pr-1869-review.md`

## CI Status

See the PR checks on `360964d2092b`.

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
