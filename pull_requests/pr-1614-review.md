---
pr: 1614
branch: fix/1613-ingestion-env-and-cleanup
title: "fix(ingestion): resolve prod DB env vars, UTC timestamps, and dead scripts.discovery refs"
author: BlueHopper6
reviewed_at: 2026-11-30
reviewer: github-actions
head_sha: 84af932978df14ff891b2bf515c901437ab84b8f
verdict: request-changes
---

# PR Review: fix(ingestion): resolve prod DB env vars, UTC timestamps, and dead scripts.discovery refs

## Summary

Automated review (#648) for PR #1614 on `fix/1613-ingestion-env-and-cleanup`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/openstates/sync_persons_to_bronze.py`
- `packages/ingestion/src/ingestion/publication/gold/create_nonprofits_gold_tables.py`
- `packages/scrapers/src/scrapers/wikidata/wikidata_integration.py`
- `tests/test_ingestion_env_and_cleanup.py`

## CI Status

See the PR checks on `84af932978df`.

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
