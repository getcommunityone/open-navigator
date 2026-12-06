---
pr: 2064
branch: fix/1469-official-name-exception-state
title: "fix(trends): tie public-official name exception to the official's state_code"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: research subagent (read-only) and coordinator
verdict: approve
---

# PR Review: fix(trends): tie public-official name exception to the official's state_code

## Summary
PR #2064 resolves #1469 to prevent a private resident who shares a name with an out-of-state elected official or legislator from passing the trending-terms privacy filter as `public_official`. It expands `int_trending_term__official_name` to grain `(name_key, state_code)` (normalizing with `upper(btrim(state_code))` and dropping null/blank states), carries `sample_states` from `int_trending_term__sample_term` into `int_trending_term__candidate`, centralizes the 2- and 3-word official-state predicate in `dbt_project/macros/trending_official_state_match.sql`, and enforces it across `int_trending_term__jurisdiction_year`, `int_trending_term__hot`, `trending_term`, and `trending_term_evidence`.

Earlier review rounds identified a Blocking privacy leak in `trending_term_evidence.sql`, a Should-fix heated-speaker leak in `int_trending_term__hot.sql`, three nits (macro deduplication, 3-word/`NULL`-state test coverage, and the live recount test filter), and a Blocking correlated `IN (SELECT ... GROUP BY ... HAVING ...)` query-plan regression introduced in `e877b38a`. All findings were resolved and verified on real Postgres across `e877b38a` and `7941f9f0`. Verdict: **approve**.

## Scope of Change
- Files changed: 12 (+498 / -44, excluding `pull_requests/pr-2064-review.md`)
- Areas touched: dbt_project / tests / web_docs
- Commits:
  - `5845616b` fix(trends): tie public-official name exception to the official's state_code
  - `d487c538` docs(pr-2064): auto-write rubric review [skip review]
  - `e877b38a` fix(trends): enforce official-state privacy filter across jurisdiction_year, hot, and evidence
  - `7941f9f0` perf(trends): replace correlated IN subquery in int_trending_term__hot with set-based INNER JOIN
- Range reviewed: `bda45fb3..7941f9f0` (`origin/main..HEAD`, excluding `pull_requests/pr-2064-review.md`)

## CI Status
| Check | Status |
|---|---|
| CI - Build & Test / Detect changed areas | pass on `5845616b` (re-verify on `7941f9f0` after push) |
| CI - Build & Test / Frontend Build | pass on `5845616b` (re-verify on `7941f9f0` after push) |
| CI - Build & Test / Documentation Build | pass on `5845616b` (re-verify on `7941f9f0` after push) |
| CI - Build & Test / API Types | pass on `5845616b` (re-verify on `7941f9f0` after push) |
| CI - Build & Test / Backend Tests | pass on `5845616b` (re-verify on `7941f9f0` after push) |
| PR conventions / PR conventions | pass on `5845616b` (re-verify on `7941f9f0` after push) |
| PR conventions / Write pull_requests/pr-N-review.md | pass on `d487c538` |
| CI - Build & Test / Docker Build Test | skipped (no Docker-relevant changes) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No credentials, tokens, API keys, `.env` values, or cookies in the diff.
- **Fabricated data in a served path:** clean. No placeholder/hard-coded figures in `api/`, `web_app/src/`, or dbt models; synthetic test names (`Sam Carter`, `Dana Brooks`, `Morgan Lee`, `Riley Quinn`) stay strictly inside `tests/db/test_trending_official_name_state_1469.py`.
- **Personal data / Privacy and data ethics (`AGENTS.md`, #1080):** clean. All four downstream models (`int_trending_term__jurisdiction_year`, `int_trending_term__hot`, `trending_term`, `trending_term_evidence`) restrict `public_official` terms to states where an official of that name serves, and `NULL`/blank states fail closed across every layer.
- **Destructive or bulky data changes:** clean. No `data/cache/` deletions, no raw/parquet/log artifacts, and all warehouse changes are in dbt.

## Strengths
- `dbt_project/macros/trending_official_state_match.sql` centralizes the 2- and 3-word `public_official` official-state predicate (NULL-safe `is distinct from 'public_official'`, `upper(btrim(...))` state normalization, and short-circuiting for non-`public_official` terms).
- Defense-in-depth enforcement across both intermediate (`int_trending_term__jurisdiction_year`, `int_trending_term__hot`) and mart (`trending_term`, `trending_term_evidence`) layers guarantees out-of-state private-resident mentions cannot leak even during mart-only rebuilds.
- `int_trending_term__official_name` cleanly enforces `(name_key, state_code)` grain with a unique index and `dbt_utils.unique_combination_of_columns` + `not_null` schema tests in `_schema_trending_terms.yml`.
- `int_trending_term__hot.sql:61-71` uses a single set-based `INNER JOIN ... GROUP BY ... HAVING` query with no correlated `SubPlan`.
- `tests/db/test_trending_official_name_state_1469.py` loads the real dbt macro and executes all 7 rendered dbt models on real Postgres (`seeded_db`), covering lowercase/null/blank official states, 2- and 3-word names, heated out-of-state speakers, and newer out-of-state evidence rows injected directly into `int_trending_term__jurisdiction_year`.

## Findings
### 🔴 Blocking (Critical)
- **Fixed on the branch (`e877b38a`):** `dbt_project/models/marts/trending_term_evidence.sql:53-59` — out-of-state private-resident excerpt leakage into `public.trending_term_evidence` is blocked by `trending_official_state_match` (in both `int_trending_term__jurisdiction_year` and `trending_term_evidence.gov`) and regression-tested with newer TX rows (`2026-09-01` vs GA `2026-06-01`).
- **Fixed on the branch (`7941f9f0`):** `dbt_project/models/intermediate/trending_terms/int_trending_term__hot.sql:61-71` — replaced the correlated `IN (SELECT ... GROUP BY ... HAVING ...)` subquery from `e877b38a` with a single set-based `INNER JOIN ... GROUP BY ... HAVING`, eliminating quadratic full-table scans of `int_trending_term__jurisdiction_year`.

### 🟡 Should fix (Important, non-blocking)
- **Fixed on the branch (`e877b38a`):** `dbt_project/models/intermediate/trending_terms/int_trending_term__hot.sql:48,57,81` — `speaker` carries `m.state_code` and `hits` filters via `trending_official_state_match`, verified by the 4-heated-TX-speakers assertion in `tests/db/test_trending_official_name_state_1469.py:325-338`.

### 🔵 Nits / suggestions (Minor)
None remaining. All three prior nits (shared dbt macro, 3-word/`NULL`-state test coverage on `trending_term`, and `name_allowed_as IS DISTINCT FROM 'public_official'` in `tests/test_trending_terms.py:231`) were addressed in `e877b38a`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1469-official-name-exception-state`, PR body says `Closes #1469`; issue #1469 has Problem, Done when, Contract, and Read first |
| Conventional Commits | Yes | Authored commits `5845616b`, `e877b38a`, and `7941f9f0` use Conventional Commits with `Co-authored-by` trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | Yes | Only pytest tests in `tests/`; nothing added to `scripts/` |
| dbt for transformations | Yes | All SQL logic lives in dbt models and `dbt_project/macros/trending_official_state_match.sql` |
| Naming | Yes | `trending_term` retains both `state_code` and `state`; internal join-key tables use `state_code`; no `dim_`/`fact_` names |
| Keys | Yes | `int_trending_term__official_name` updates unique index and schema tests to `(name_key, state_code)`; `trending_term` and `trending_term_evidence` contracts and ODCS files remain valid |
| Calendar years | n/a | Unchanged (`year_a`/`year_b` remain `int` in dbt, string on the wire) |
| Scope label matches filter | Yes | `trending_term`, `trending_term_evidence`, `int_trending_term__jurisdiction_year`, and `int_trending_term__hot` all scope `public_official` terms to official states |
| Match evidence on filtered tiles | Yes | `trending_term_evidence` restricts `public_official` evidence to official states matching `trending_term` |
| Docs | Yes | `web_docs/docs/development/trending-terms-and-hot-words.md` updated in the same PR covering all four downstream models |
| Telemetry and logging | n/a | No API or package Python code modified |
| Tests | Yes | Real-Postgres test covers the macro and all 7 trending dbt models including 2-/3-word names, `NULL` states, heated out-of-state speakers, and newer out-of-state evidence |
| Shared libraries | n/a | `packages/` untouched |

## Test Coverage
Run locally on `7941f9f0` (and `e877b38a` for unchanged Python/ODCS files):
- `REQUIRE_DB_TESTS=1 pytest -p no:cacheprovider -v tests/db/test_trending_official_name_state_1469.py tests/test_trending_terms.py` -> **9 passed, 5 skipped (live warehouse)**
- `ruff check --no-cache tests/db/test_trending_official_name_state_1469.py tests/test_trending_terms.py` -> **All checks passed**
- `python -m models.odcs --check` -> **135 ODCS v3.1.0 contracts and ODPS v1.0.0 data products valid**
- `dbt compile --no-partial-parse --select int_trending_term__hot` -> verified (exit 0)

## Verdict
**approve.** All prior Blocking, Should-fix, and Nit findings are resolved and verified locally. Push `7941f9f0` plus this review file and squash-merge once all required CI checks are green on the final head commit.
