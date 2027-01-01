---
pr: 6000
branch: fix/5972-leaflet-after-tests
title: "fix(web_app): a map that loads after a test no longer fails the whole run (#5972)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: claude-code
head_sha: a7bc99213a59d5de26ebe9a295c8809e7424b8ff
verdict: approve
---

# PR Review: fix(web_app): a map that loads after a test no longer fails the whole run (#5972)

## Summary

Our maps load lazily, so in a test without a browser window the map library can load after the test has passed and fail the
whole run with "window is not defined". The test runner now lets go of that one error, by its message and its source in
`node_modules/leaflet`. Every other unhandled error still fails the run.

## Scope of Change

- `web_app/leafletAfterTests.test.ts`
- `web_app/leafletAfterTests.ts`
- `web_app/tsconfig.node.json`
- `web_app/vite.config.ts`

## CI Status

See the PR checks on `a7bc99213a59`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Reproduced first: the run ended with exit code 1 before the change and 0 after it.
- The rule needs both the message and the library's own path, and a test covers an error that only looks like it.
- No site code changes: only the test settings.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

None.

## Verdict

**approve**
