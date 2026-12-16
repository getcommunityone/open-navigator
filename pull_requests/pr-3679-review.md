---
pr: 3679
branch: fix/2890-local-legislation-edges
title: "fix(dbt): keep local legislation numbers, titles, and final readings"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(dbt): keep local legislation numbers, titles, and final readings

## Summary
`int_local_legislation__mention` now keeps one item per number in a plural list, a suffix such as `-7B`, and a short letter-digit code only when the text says "No." or "Number". Titles lose markdown, a following bullet, and a `)` glued to the number. Seed `local_legislation_final_reading` promotes an adoption on second reading for New Jersey ordinances (N.J.S.A. 40:49-2), and a name-only row shares the one known `jurisdiction_id` for that state, name, type and number. The unit tests pass. The warehouse models were not rebuilt, because a `dbt run` would run the foreign-key hook that was already waiting behind the `topic_place_meeting` lock. Verdict is approve-with-nits.

## Scope of Change
- Files changed: 7 (+351 / -43, excluding generated files)
- Areas touched: dbt_project / web_docs
- Commits: `5dbfd3bd5` fix(dbt): keep local legislation numbers, titles, and final readings; `362c5931c` merge origin/main into fix/2890-local-legislation-edges
- Range reviewed: `origin/main...HEAD` (`5dbfd3bd5` against main after the merge)

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pending on the pre-review head; re-checked before merge |
| Documentation Build (Docusaurus) | pending on the pre-review head; re-checked before merge |
| Backend Tests (Python) | pending on the pre-review head; re-checked before merge |
| API Types (OpenAPI -> TypeScript) | pending on the pre-review head; re-checked before merge |
| PR conventions | not reported yet |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Pre-commit secret scan passed. A search of the diff found no keys, passwords, tokens or cookies.
- Fabricated data: clean. No served civic figures were invented. The seed row cites N.J.S.A. 40:49-2. Unit-test numbers follow the existing Pelham fixtures and the issue's own examples.
- Personal data: clean. No private person, home address or sensitive trait is added.
- Destructive or bulky data changes: clean. No cache deletion and no warehouse change outside dbt. The seed is not loaded until a later `dbt seed`.

## Strengths
- The number, title, reading and merge cases each have a unit test, and the existing mention and status tests still pass.
- Second reading is promoted only when the text is an adoption on that reading and the seed names that state or city and item type. "approved 7-0; second reading Dec 8" stays `second_reading`.
- Two different `jurisdiction_id`s for the same name are not collapsed.
- `dbt ls` without `+` lists only the three models and the seed.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- After the next rebuild of `int_local_legislation__mention`, spot-check cities that number a consent calendar `R1` or `J1` (Peekskill, Pueblo). The issue's done-when drops those unless the text says "No.", and the current warehouse has 249 such codes. No code change in this PR.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/2890-local-legislation-edges`. PR says `Closes #2890`. Issue has Problem, Done when, Contract, Read first. Dated line names the seed. |
| Conventional Commits | Pass | `fix(dbt): ...` |
| No fabricated data | Pass | See scans. |
| New Python in `packages/` | Pass | No Python added. Nothing under `scripts/`. |
| dbt for transformations | Pass | SQL only. |
| Naming | Pass | No `dim_` / `fact_`. Seed is not a public table. |
| Keys | Pass | `local_legislation` and `local_legislation_action` keep their keys. No new public columns. |
| Calendar years | Pass | No new year column. Numbers stay text. |
| Scope label matches filter | Pass | No UI. |
| Match evidence on filtered tiles | Pass | No UI. |
| Docs | Pass | Updates the two development pages that describe this model. |
| Telemetry and logging | Pass | No new service. |
| Tests | Pass | Unit tests cover each done-when case. |
| Shared libraries | Pass | No package change. |

## Test Coverage
Unit tests run locally with `DBT_PROFILES_DIR` at the main checkout's `dbt_project`: `local_legislation_mentions_from_open_publica`, `local_legislation_mentions_from_event_bill`, `local_legislation_mention_number_edges`, `local_legislation_mention_same_government`, `local_legislation_status_from_readings`, and `local_legislation_one_item_from_both_sources` passed together. `local_legislation_mention_titles_and_final_reading` failed once because omitted columns were compared as null, then passed after every expected row named `item_type` and `title`.

No warehouse rebuild. `dbt run` would execute `ensure_declared_foreign_keys`, which was waiting on `gold.survey_area_estimate` while another session holds `topic_place_meeting`. A read-only check of 30 current rows found the bugs this PR fixes (249 letter-digit codes, 3 numbers cut at `2026-04.13`, 19 New Jersey adoptions on second reading still `second_reading`). That check is not a rebuilt table.

## Verdict
approve-with-nits. Nothing blocks merge once the required checks are green. The nit is a watch item for the next rebuild, not a change to this PR.
