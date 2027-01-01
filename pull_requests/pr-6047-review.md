---
pr: 6047
branch: feat/6044-two-sided-reels
title: "feat(reels): two-sided reels with people and organizations for and against (#6044)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: f5db6c0f847133e2925f9f67dabea5c7cf399985
verdict: approve
---

# PR Review: feat(reels): two-sided reels with people and organizations for and against (#6044)

## Summary

Automated review (#648) for PR #6047 on `feat/6044-two-sided-reels`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/pyproject.toml`
- `packages/ingestion/src/ingestion/meetings/reel_export.py`
- `packages/ingestion/src/ingestion/meetings/reel_fonts/OFL.txt`
- `packages/ingestion/src/ingestion/meetings/reel_fonts/PlayfairDisplay.ttf`
- `packages/ingestion/src/ingestion/meetings/reel_fonts/SourceSans3.ttf`
- `packages/ingestion/src/ingestion/meetings/reel_plans/sides/roseville-plate-cameras.yaml`
- `packages/ingestion/src/ingestion/meetings/reel_plans/sides/tuscaloosa-short-term-rentals.yaml`
- `packages/ingestion/src/ingestion/meetings/reel_sides.py`
- `packages/ingestion/tests/test_reel_sides.py`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `f5db6c0f8471`.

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
