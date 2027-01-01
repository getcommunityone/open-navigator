---
pr: 6002
branch: fix/6001-saved-answers-code-version
title: "fix(api): answers saved by the old code are not served after an update (#6001)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: claude-code
head_sha: 9151b676c8a659175d5d2faa9db17a894262de7b
verdict: approve
---

# PR Review: fix(api): answers saved by the old code are not served after an update (#6001)

## Summary

Saved answers on disk were filed by the data's version only, and they outlive a restart, so a code update kept serving the
old code's answers for up to six hours. They are now filed under a hash of the API's own code as well.

## Scope of Change

- `api/main.py`
- `api/version.py`
- `packages/core-lib/src/core_lib/http/response_cache.py`
- `tests/test_response_cache_code_version_6001.py`
- `web_docs/docs/development/api-warm-up.md`

## CI Status

See the PR checks on `9151b676c8a6`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- The cause was seen, not guessed: the same request answered `X-Cache: SHARED` without the new field, and with it once the
  query string differed.
- The hash is of file contents, so a new checkout of the same code keeps its saved answers, and all workers agree.
- Nothing changes for an app that gives no code version: the file names stay as they were.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- Reading the files adds about half a second to the API's start.

## Verdict

**approve**
