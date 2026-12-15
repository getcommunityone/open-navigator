---
pr: 3850
branch: feat/3129-unemployment-help-api
title: "feat(api): unemployment claim link and phone by state for the jobs map"
author: claude (cloud worker 5)
reviewed_at: 2026-12-15
reviewer: general-purpose subagent (read-only) + cloud worker 5
verdict: approve-with-nits
---

# PR Review: feat(api): unemployment claim link and phone by state for the jobs map

## Summary
First part of #3129 (Refs). Adds `GET /api/jobs/unemployment-help?state=XX`, which reads `public.state_unemployment_help` (the issue's contract) and returns the state's row or `null`. No data is loaded yet, so it answers `null` until the loader and the dbt model land. Verdict: approve-with-nits.

## Scope of Change
- Areas touched: api (new route, registered in `main.py` and `app.py`), tests, web_docs
- Range reviewed: `origin/main...feat/3129-unemployment-help-api`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see PR checks |
| Documentation Build | see PR checks |
| Backend Tests | see PR checks |
| API Types | see PR checks (CI regenerates types; no frontend consumer yet) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none.
- Fabricated data: none served. A missing state, a missing table, or a row with no claim site and no phone all answer `null`. Test rows use example.org links and 555 numbers, in tests only.
- Personal data: none. The rows are state agencies' public claim channels.
- Destructive data changes: none.

## Verified
- No route clash: no other router uses the `/jobs` prefix.
- `response_model=StateUnemploymentHelp | None` returns a 200 `null` body.
- A missing `state` gives 422; a malformed one gives 400. Only http(s) links are served.

## Findings
### 🔴 Blocking
None.

### 🟡 Should fix
- Fixed in this PR: the 503 path now has a test. A database failure answers 503, not `null`.

### Nits
- The endpoint always answers `null` until `state_unemployment_help` exists. The PR and the docs say so; the loader, the dbt model and the map line remain on #3129.

## Local checks
- `pytest tests/test_api_jobs_unemployment_help_3129.py`: 6 passed.
- `ruff check`: clean.
