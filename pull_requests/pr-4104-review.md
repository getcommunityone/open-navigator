---
pr: 4104
branch: feat/2767-league-save-tasks
title: "feat(ingestion): queue refused league directory pages for a person to save"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 3b30c6adaeb93bf3a3eefd3bb5f6a81efd61a2cd
verdict: approve
---

# PR Review: feat(ingestion): queue refused league directory pages for a person to save

## Summary

Automated review (#648) for PR #4104 on `feat/2767-league-save-tasks`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/state_directories/save_page_queue.py`
- `packages/scrapers/tests/test_save_page_queue_league_2767.py`
- `web_docs/docs/data-sources/google-website-lookup.md`

## CI Status

See the PR checks on `3b30c6adaeb9`.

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
