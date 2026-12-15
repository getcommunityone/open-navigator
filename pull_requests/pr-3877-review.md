---
pr: 3877
branch: feat/2537-url-check-dbt
title: "feat(dbt): stage website URL checks and keep each jurisdiction's latest check"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (cloud worker 2)
verdict: approve
---

# PR Review: feat(dbt): stage website URL checks and keep each jurisdiction's latest check

## Summary
Adds a staging view over the URL-check history and an intermediate "latest check per jurisdiction" table, both new
leaves (no existing model changes, nothing in `public`). The `load_relation` guard keeps builds green before the first
check run. Ran on a throwaway Postgres: models and tests pass, and the logic is right on sample rows. It touches dbt, so
it waits for the owner's rebuild (`hold: dbt rebuild`). Verdict: approve.

## Scope of Change
-  6 files changed, 130 insertions(+), 2 deletions(-)
- Areas touched: dbt_project, web_docs
- Commits: a86c5fc2 feat(dbt): stage website URL checks and keep each jurisdiction's latest check
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | pending at time of writing; see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: none; sample rows were only in the local test database. Personal data: none.
- Destructive data changes: none (new models only; bronze stays append-only).

## Strengths
- New leaves only: `dbt ls --select stg_jurisdiction_url_check+` shows no downstream model is affected.
- Treats `robots` / `host_blocked` as "not checked" rather than broken.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `int_jurisdiction_website_check_latest` takes the latest check across all of a jurisdiction's URLs; the mart slice
  may want the status of the URL it serves specifically.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch names issue | Yes | #2537 |
| Transformations in dbt | Yes | |
| PK on public models | N/A | not in `public`; PK tested unique/not_null |
| dbt changes held | Yes | `hold: dbt rebuild` |
| Docs with the change | Yes | `jurisdiction-url-checks.md` |

## Test Coverage
dbt parse clean; local Postgres `dbt run` 2/2 and `dbt test` 7/7, plus the empty-source path.

## Verdict
approve. Merge after the owner's dbt rebuild.
