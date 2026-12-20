---
pr: 4975
branch: feat/4974-participation-extractor-quality
title: "feat(scrapers): scan li/div/mailto, filter social share links, and load 37 verified cities (#4974)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: eebf81c3aa3f8799cbc37f127006a5b39535af6e
verdict: approve
---

# PR Review: feat(scrapers): scan li/div/mailto, filter social share links, and load 37 verified cities (#4974)

## Summary

Automated review (#648) for PR #4975 on `feat/4974-participation-extractor-quality`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/seeds/meeting_participation_curated.csv`
- `packages/scrapers/src/scrapers/platforms/participation_instructions.py`
- `packages/scrapers/tests/test_participation_instructions.py`

## CI Status

See the PR checks on `eebf81c3aa3f`.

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
