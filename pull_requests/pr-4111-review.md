---
pr: 4111
branch: feat/2767-league-read-saved
title: "feat(ingestion): read saved league pages before fetching them"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: e8dd39740fd900129e82fabf59ea3d891ff13d6c
verdict: approve
---

# PR Review: feat(ingestion): read saved league pages before fetching them

## Summary

Automated review (#648) for PR #4111 on `feat/2767-league-read-saved`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/leagueofcities/download_league_city_directories.py`
- `packages/scrapers/src/scrapers/state_directories/save_page_queue.py`
- `packages/scrapers/tests/test_league_reads_saved_pages_2767.py`
- `web_docs/docs/data-sources/google-website-lookup.md`

## CI Status

See the PR checks on `e8dd39740fd9`.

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
