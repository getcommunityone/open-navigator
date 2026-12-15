---
pr: 3680
branch: fix/2924-retired-youtube-place-ids
title: "fix(dbt): map retired YouTube place ids onto live jurisdictions"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator
head_sha: c6ed3b98351ab8be6b519ed7cc385c8283b3a51f
verdict: approve
---

# PR Review: fix(dbt): map retired YouTube place ids onto live jurisdictions

## Summary

`event_youtube_with_jurisdiction.jurisdiction_id` keeps an id that already names a `jurisdictions` row. A legacy `municipality_`, `county_`, `township_`, `school_district_` or `state_` id becomes the one live row with that census type and geoid, or null when that pair is not exactly one row. No column is added. Reviewed attribution, including a null place, still wins. A relationships test guards the contract.

The compiled select was run read-only against the local warehouse: 269,619 rows before and after, 269,619 distinct `video_id`, and the 352 rows (50 ids) missing from `jurisdictions` become 0. The installed view was not replaced, because another session holds a share lock on it while building `topic_place_meeting`. That limit is stated in the PR and matches the instruction not to sit on the foreign-key hook. Verdict is approve.

## Scope of Change

- Files changed: 3 (+190 / −72, excluding this review)
- Areas touched: dbt_project, web_docs
- Commits: `c6ed3b983` fix(dbt): map retired YouTube place ids onto live jurisdictions
- Range reviewed: `fbd7ba0a2..c6ed3b983`

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | in progress at review time |
| Documentation Build (Docusaurus) | in progress at review time |
| Backend Tests (Python) | in progress at review time |
| API Types (OpenAPI -> TypeScript) | in progress at review time |
| PR conventions | waiting on this review file |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. Pre-commit secret and private-key hooks passed on the commit. No credentials in the diff.
- Fabricated data: clean. The model does not hard-code counts. The Northport example in the schema description is a real id pair (181 catalog rows on `municipality_0155200` map to `northport_0155200`). Counts in the PR body come from the warehouse queries, not from a served fallback.
- Personal data: clean. Place ids only.
- Destructive data changes: clean. The view definition changes; no rows, cache files or tables are deleted. Bronze is left raw.

## Strengths

- The legacy prefix chooses the census type, so a shared 7-digit geoid does not move a city video onto a school district. Auburn WA gained the 4 `municipality_5303180` rows (140 to 144); Granger School District did not. Brockton gained the 1 `municipality_2509000` row (614 to 615); Norton School District stayed at 3.
- Row count and distinct `video_id` stayed 269,619, so the new joins do not fan out.
- `jurisdictions` and `int_jurisdictions` agree on name, `state_code` and state for every shared id (0 mismatches), so videos that already had a live id keep the same healed name.
- The governed page `web_docs/docs/data-sources/youtube-discovery.md` states the rule.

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
| Issue first | yes | Branch `fix/2924-retired-youtube-place-ids`. PR says `Closes #2924`. Issue has Problem, Done when, Contract, Read first. |
| Conventional Commits | yes | `fix(dbt): map retired YouTube place ids onto live jurisdictions` |
| No fabricated data | yes | Counts are warehouse measurements. |
| New Python in `packages/` | yes | No Python added. Nothing under `scripts/`. |
| dbt for transformations | yes | The repair is in the serving view. |
| Naming | yes | `state_code` and `state` both still selected. No dim/fact names. |
| Keys | yes | Relationships test to `jurisdictions.jurisdiction_id`. The model is a view, so Postgres cannot hold a foreign key. |
| Calendar years | yes | No year column added. |
| Docs | yes | `web_docs/docs/data-sources/youtube-discovery.md` |
| Tests | yes | Relationships test plus `tests/db/test_event_policy_decision_dates_1998.py`, which failed in CI until the fixture created `tmp_jurisdictions`. |

## Test Coverage

The relationships test is the regression test named in the issue. `tests/db/test_event_policy_decision_dates_1998.py` renders this view, so it now creates `tmp_jurisdictions` and checks three ids: `municipality_0155200` becomes `northport_0155200`, `municipality_5303180` becomes Auburn WA rather than the school district that shares that geoid, and `not_a_place` is null. That test passed locally (`1 passed`). The first CI run failed on the old fixture (`relation "tmp_jurisdictions" does not exist`); the fixture update is the fix.

`dbt compile --select event_youtube_with_jurisdiction` succeeded. `dbt ls --select event_youtube_with_jurisdiction+` includes `topic_place_meeting`; that model was not rebuilt. `dbt run` and `dbt test` were not left running: replacing the view needs an exclusive lock, and the on-run-end foreign-key hook waits on the locked chain.

## Verdict

approve. Required CI still has to go green before merge. The warehouse view stays on the previous definition until a later `dbt run --select event_youtube_with_jurisdiction` can take the lock.
