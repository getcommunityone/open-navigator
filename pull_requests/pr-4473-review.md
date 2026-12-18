---
pr: 4473
branch: cursor/fix-4471-nickname-cache-ttl-c8ad
title: "fix(api): treat unset nickname cache as needing a live check"
author: cursoragent
reviewed_at: 2026-12-18
reviewer: coordinator
verdict: approve
---

# PR Review: fix(api): treat unset nickname cache as needing a live check

## Summary

Fixes a CI flake where `place_nicknames_served` treated `_NICKNAMES_SERVED["at"] = 0.0` as a recent check when `time.monotonic()` was still under 300s on a fresh runner, skipping `to_regclass` and nickname SQL. The cache now seeds `at` as `None` and applies the TTL only after a live check. A young-monotonic regression test covers the failure mode. Verdict: **approve** — small, targeted, matches Done when, no API shape change.

## Scope of Change

- Files changed: 4 (+ substantive API/test fix; branch also carries Cursor cloud PR-conventions acceptance from #4451 cherry-pick)
- Areas touched: api / tests / (pr_conventions + AGENTS.md via cherry-pick already on branch)
- Commits:
  - `660578dae` fix(api): treat unset nickname cache as needing a live check
  - `50c1832b9` chore(ci): accept Cursor cloud agent branch names in PR conventions
- Range reviewed: `origin/main..HEAD` (nickname fix focus: `search_postgres.py`, `test_api_search_place_nicknames_4425.py`)

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |
| PR conventions | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean
- Fabricated data in served path: clean
- Personal data / privacy ethics: clean
- Nonprofit / neutral: clean (no legislation, candidates, religion, or giving)
- Destructive or bulky data changes: clean

## Strengths

- Root cause matches the CI failure mode exactly (`at: 0.0` vs young monotonic).
- Contract preserved: first miss still runs `to_regclass` once; TTL still suppresses repeat checks.
- Regression test patches `monotonic` to `42.0` and asserts the live check runs.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

None.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Closes #4471; four parts present; branch `cursor/fix-4471-…-c8ad` |
| Conventional Commits | yes | `fix(api): …` |
| No fabricated data | yes | |
| New Python in `packages/` | n/a | API route fix only |
| Tests | yes | fixture + young-monotonic regression |
| Docs | n/a | no behaviour contract beyond internal cache sentinel |

## Test Coverage

- Local: `PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_api_search_place_nicknames_4425.py` → 7 passed
- Covers first-check-on-young-clock, TTL re-check suppression, and existing nickname join / unserved-table cases

## Verdict

**approve** — hold for human APPROVE / do not merge per overnight worker instructions.
