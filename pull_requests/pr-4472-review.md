---
pr: 4472
branch: cursor/fix-4471-nickname-served-ttl-c8ad
title: "fix(api): never skip place_nickname check when cache is unset"
author: cursoragent
reviewed_at: 2026-12-18
reviewer: cursor-cloud-agent (/pr-review)
head_sha: df9c323bd2057fd4b852b69d0f8b09615c289040
verdict: approve
---

# PR Review: never skip place_nickname check when cache is unset (#4471)

## Summary

Fixes a CI flake where `place_nicknames_served` treated `_NICKNAMES_SERVED["at"] = 0.0`
as already checked. On a young runner (`time.monotonic() < 300`) it returned without
calling `to_regclass`, so nickname place search SQL never ran. The cache now uses
`at is None` for never-checked and always does a live check in that case. Tests cover
monotonic under 300s and TTL recheck. **approve** — small, targeted, verified locally.
Do not merge until a human APPROVE (owner request).

## Scope of Change

- Files changed: 6 (fix + conventions cherry-pick + this review)
- Areas touched: api, tests, ci (conventions)
- Commits:
  - `06cdecc62` chore(ci): accept Cursor cloud agent branch names in PR conventions
  - `df9c323bd` fix(api): never skip place_nickname check when cache is unset
- Range reviewed: `origin/main..HEAD` (feature commits)

## CI Status

| Check | Status |
|---|---|
| Required checks | pending on push |
| Local pytest nickname suite | 7 passed |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean
- **Fabricated data:** clean — test rows are fixtures, not served stand-ins
- **Personal data / privacy:** clean
- **Nonprofit / neutral:** clean
- **Destructive / bulky data:** clean

## Strengths

- Sentinel is explicit (`None`) instead of a numeric zero that collides with young clocks.
- Positive cache still short-circuits; negative cache keeps the 5-minute TTL after a real check.
- Autouse conftest (`at: inf`) still suppresses the check for unrelated tests.
- Regression test patches `time.monotonic` to `12.0`.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

1. Once `ok` is True the function never rechecks (pre-existing). Fine if the table
   does not disappear mid-process; document only if that becomes a real case.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `Closes #4471`; branch `cursor/fix-4471-…-c8ad` |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| Tests | ✅ | young-monotonic + TTL recheck |
| Docs | ✅ | no behaviour doc change required beyond code |

## Test Coverage

- Local: `pytest tests/test_api_search_place_nicknames_4425.py` → **7 passed**
  (includes `test_never_checked_cache_queries_when_monotonic_is_under_five_minutes`).

## Verdict

**approve** — fix matches the issue Done when. Hold merge for human APPROVE.
