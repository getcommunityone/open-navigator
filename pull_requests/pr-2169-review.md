---
pr: 2169
issue: 1202
branch: feat/1202-period-compare-coverage
title: "feat(api): period-compare says when the yearly counts aren't loaded"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: coordinator (Claude Opus 5.5); the author of the change, so not an independent read
verdict: approve-with-nits
---

# PR Review: feat(api): period-compare says when the yearly counts aren't loaded

## Summary

`/period-compare` gains `coverage_available`, like `/timeline`, and the dumbbell says which of its two empty cases
applies. Small, tested on both sides, no data change. Nothing blocks.

## Scope of Change

- Files changed: 7 (+81 / -7), plus this review file
- Areas touched: api, web_app, web_docs
- Range reviewed: merge base with `main` (61324da)..the code commit

## CI Status

Queued when this was written. Local: full Python suite 4606 passed, 93 skipped (main 4604 / 93); vitest 1699 passed;
`tsc --noEmit` and eslint clean.

## Scans (secrets, fabricated data, personal data, destructive data changes)

Clean. No figure is added; the field is a boolean the server already computed.

## Strengths

- Reuses the existing `_exists` check, so the new field costs no query.
- The message is a pure helper with its own test, not logic buried in JSX.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

1. `api.types.ts` did not change: the generated schema doesn't include the topics timeline router. The hand-written
   client type was updated instead. The API Types check regenerates and type-checks either way.
2. Not seen in a browser.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `Closes #1202`; branch named for it |
| Conventional Commits | Yes | `feat(api): ...` with the co-author trailer |
| Tests | Yes | Backend and frontend tests failed before the change |
| Docs | Yes | `development/story-charts-timeline-dumbbell.md` |

## Verdict

approve-with-nits. Nothing must change first.
