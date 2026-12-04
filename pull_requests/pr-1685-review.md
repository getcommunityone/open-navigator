---
pr: 1685
branch: fix/1684-gdelt-dropped-connection
title: "fix(ingestion): try a dropped GDELT connection once more, and stop cleanly"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: python-packages-specialist subagent (read-only) and coordinator (Claude Code)
head_sha: 8fb8fda6
verdict: approve-with-nits
---

# PR Review: fix(ingestion): try a dropped GDELT connection once more, and stop cleanly

## Summary

The GDELT bulk loader died with a traceback when GDELT's file server dropped a connection, which happened in two of
its first three real runs. The PR tries a dropped connection or timeout once more after a pause, and ends the run
with one error line and exit code 2 when GDELT refuses, errors or stays unreachable. A read-only subagent reviewed
the first commit and found two more paths that still ended in a traceback, plus two minor points. The second
commit fixes all four with tests. Verdict: approve-with-nits.

## Scope of Change

- Files changed: 3, plus this review file
- Areas touched: packages (ingestion), web_docs
- Commits:
  - `b6abb78b` fix(ingestion): try a dropped GDELT connection once more, and stop cleanly
  - `1822c41a` docs(pr-1685): auto-write rubric review [skip review] (replaced by this file)
  - `8fb8fda6` fix(ingestion): end the GDELT run cleanly on a robots.txt refusal or a server error
- Range reviewed: `f2e7b0ec..8fb8fda6` (the subagent read `b6abb78b`; the coordinator read `8fb8fda6`)

## CI Status

The checks run on the head commit after this file is pushed, and the merge waits for them. On `1822c41a`, PR
conventions passed and the four required checks were still running when read.

| Check | Status |
|---|---|
| Documentation Build (Docusaurus) | pending when read |
| Frontend Build (TypeScript + Vite) | pending when read |
| Backend Tests (Python) | pending when read |
| API Types (OpenAPI -> TypeScript) | pending when read |
| PR conventions (linked issue) | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The repo's secret and private-key hooks passed on both commits.
- Fabricated data in a served path: clean. No served path changes. The numbers added to the design page were read
  from the warehouse after the first day's load.
- Personal data: clean.
- Privacy and data ethics: clean. A 403 or 429 is never retried: the retry only wraps a dropped connection or
  timeout, once, after ten seconds. A robots.txt refusal ends the run.
- Destructive or bulky data changes: clean.

## Strengths

- The retry is narrow: one more try, only for a transport error, never for a status the server chose to send.
- A stopped file is fetched before anything is written, so it cannot be half-landed, and it is left out of the
  file log so the next run reads it.

## Findings

Line numbers are at `b6abb78b`.

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **`gdelt_gkg.py:351` with `community_events.py:369`: a robots.txt refusal still ended in a traceback.**
   `PoliteFetcher.get` raises `PermissionError` when robots.txt disallows the URL, answers 401, 403, 429 or 5xx, or
   could not be read. `main()` caught only `GdeltUnavailable`. Fixed: `get_with_retry` turns it into
   `GdeltUnavailable`, with no retry (`test_robots_disallow_or_unreadable_stops_cleanly`, and a `main()` test).
2. **`gdelt_gkg.py:371, 457`: an HTTP 500 on a file, or a 404 or 500 on `lastupdate.txt`, raised
   `httpx.HTTPStatusError`.** Fixed: `stop_unless_ok` raises `GdeltUnavailable` for any error status; other
   `httpx.HTTPError`s (too many redirects) stop the same way. Neither is retried.

### 🔵 Nits / suggestions (Minor)

3. **`gdelt_gkg.py:346`: the docstring promised "a new connection".** The retry goes through the same client, so
   the wording now says only that one more try is made.
4. **No test called `main()`.** Added three: exit code 2 after two drops (two requests in all), exit code 2 on 403,
   429, 500, 404 and a robots.txt refusal (one request each), and exit code 0 when `lastupdate.txt` drops once.

Still open, by design:

- When the very first request (robots.txt) drops, `PoliteFetcher` stays out of that host for the run, so the run
  ends with exit code 2 and reads nothing. That is the shared fetcher's rule and is left alone here. The next run
  reads the files, which is what `--resume` (#1682) is for.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1684-gdelt-dropped-connection`; `Closes #1684`; four parts present |
| Conventional Commits | Yes | Every commit; agent commits carry the co-author trailer |
| No fabricated data | Yes | Page numbers come from the warehouse |
| New Python in `packages/` | Yes | |
| dbt for transformations | n/a | |
| Naming | n/a | |
| Keys | n/a | No table change |
| Calendar years | n/a | |
| Scope label matches filter | n/a | |
| Match evidence on filtered tiles | n/a | |
| Docs | Yes | The design page says how a drop and a refusal are handled, and records the first day landed |
| Telemetry and logging | Yes | `loguru`; one error line on a stop |
| Tests | Yes | Each fix has a test that failed before it; a bug fix with regression tests |
| Shared libraries | Partly | New and neighbouring ingestion tests pass (94). The 28 parquet tests that fail locally are #1632 |

## Test Coverage

Tested: one drop then success, two drops, no retry on 403, 429, 500 or a robots.txt refusal, the file log after a
stop, and `main()`'s exit code in each case. No test makes a network call or a real sleep (the suite runs in about
two seconds).

Not tested: a live drop. It is intermittent on GDELT's side; the tests raise the same exception classes
(`httpx.RemoteProtocolError`, `httpx.ReadTimeout`).

## Verdict

**approve-with-nits.** Nothing blocks the merge. The four findings are fixed on the branch; the second fix commit
was read by the coordinator, not re-read by the subagent.
