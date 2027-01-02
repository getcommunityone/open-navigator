---
pr: 6091
branch: feat/6089-full-side-reels
title: "feat(reels): one full reel for each side, each leading to the other (#6089)"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: github-actions
head_sha: f5477dbb941386fcb17d2655f5f2d49f7d61001d
verdict: approve
---

# PR Review: feat(reels): one full reel for each side, each leading to the other (#6089)

## Summary

Automated review (#648) for PR #6091 on `feat/6089-full-side-reels`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/meetings/reel_export.py`
- `packages/ingestion/src/ingestion/meetings/reel_plans/sides/windsor-plate-cameras.yaml`
- `packages/ingestion/src/ingestion/meetings/reel_sides.py`
- `packages/ingestion/src/ingestion/meetings/reel_words.py`
- `packages/ingestion/tests/test_reel_sides.py`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `f5477dbb9413`.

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
