---
pr: 2210
branch: feat/2209-title-regex
title: "feat(scrapers): load_youtube_for_jurisdiction keeps only titles matching --title-regex"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 8627fad54fad213a247c1219f2573a946c210010
verdict: approve
---

# PR Review: feat(scrapers): load_youtube_for_jurisdiction keeps only titles matching --title-regex

## Summary

Automated review (#648) for PR #2210 on `feat/2209-title-regex`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/youtube/load_youtube_events_to_postgres.py`
- `packages/scrapers/src/scrapers/youtube/load_youtube_for_jurisdiction.py`
- `packages/scrapers/tests/test_title_regex_filter_2209.py`

## CI Status

See the PR checks on `8627fad54fad`.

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
