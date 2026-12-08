---
pr: 2517
branch: perf/2512-events-text-search-view
title: "perf(dbt): make events_text_search incremental with an optional full run"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 0aaa5c34bee1eddbb66feb5ea42905193642f686
verdict: approve
---

# PR Review: perf(dbt): make events_text_search incremental with an optional full run

## Summary

Automated review (#648) for PR #2517 on `perf/2512-events-text-search-view`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/events_text_search_sync.sql`
- `dbt_project/models/intermediate/int_event_video_keys.sql`
- `dbt_project/models/marts/events_text_search.sql`
- `tests/db/test_events_text_search_incremental_2512.py`
- `web_docs/docs/development/incremental-nightly-build.md`

## CI Status

See the PR checks on `0aaa5c34bee1`.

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
