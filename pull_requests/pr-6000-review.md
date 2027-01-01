---
pr: 6000
branch: fix/5972-leaflet-after-tests
title: "fix(web_app): a map that loads after a test no longer fails the whole run (#5972)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: a7bc99213a59d5de26ebe9a295c8809e7424b8ff
verdict: approve
---

# PR Review: fix(web_app): a map that loads after a test no longer fails the whole run (#5972)

## Summary

Automated review (#648) for PR #6000 on `fix/5972-leaflet-after-tests`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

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
