---
pr: 3326
branch: feat/3180-read-every-known-portal
title: "feat(scrapers): read upcoming meetings from every known meeting portal (#3180)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 766220c403f0499a2508e343f6f8a1a1a0a2cc7c
verdict: approve
---

# PR Review: feat(scrapers): read upcoming meetings from every known meeting portal (#3180)

## Summary

Automated review (#648) for PR #3326 on `feat/3180-read-every-known-portal`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.claude/commands/nightly-crawl.md`
- `dbt_project/models/staging/_schema_stg_platform_meetings.yml`
- `dbt_project/models/staging/_staging.yml`
- `packages/scrapers/src/scrapers/platforms/doctext.py`
- `packages/scrapers/src/scrapers/platforms/run.py`
- `packages/scrapers/tests/test_platforms_doctext.py`
- `packages/scrapers/tests/test_platforms_known_sources_3180.py`
- `web_docs/docs/development/topic-upcoming.md`

## CI Status

See the PR checks on `766220c403f0`.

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
