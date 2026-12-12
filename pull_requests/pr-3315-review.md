---
pr: 3315
branch: fix/3305-json-nul
title: "fix(scrapers): drop NULs inside JSON values before the jsonb write (#3305)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 021d9cd6461b6a0375a2e305ccc7c16f9617db2b
verdict: approve
---

# PR Review: fix(scrapers): drop NULs inside JSON values before the jsonb write (#3305)

## Summary

Automated review (#648) for PR #3315 on `fix/3305-json-nul`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/platforms/store.py`
- `packages/scrapers/tests/test_platforms.py`

## CI Status

See the PR checks on `021d9cd6461b`.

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

## Coordinator review

- Removes NULs from every string in a JSON value, keys included, before json.dumps. jsonb refuses the \\u0000 escape, and the old text-level strip could not see it. Recursion covers dict, list and tuple. Other values pass through unchanged.
- Test covers nested raw, votes_json and a caption cue. test_platforms 32/32.

Verdict: **approve**.
