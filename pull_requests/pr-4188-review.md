---
pr: 4188
branch: docs/4185-marts-a-l
title: "docs(dbt): describe every column of marts models a-l"
author: claude (cloud worker 1 of 4 on #4185)
reviewed_at: 2026-12-17
reviewer: coordinator (descriptions drafted by four forked agents, spot-checked against SQL by the coordinator)
verdict: approve
---

# PR Review: docs(dbt): describe every column of marts models a-l

## Summary
This PR covers the 136 marts models whose file names start with a through l. It fills every blank model and column description in their yml files. It also completes the column lists of the non-enforced models against their final SELECT, and adds a yml for `ballot_measures`. It changes yml description text and column lists only, with no SQL, tests, data types or constraints. `dbt parse` passes, and the manifest shows 2,136 columns across the 136 models with none blank. Spot-checks against the SQL agreed with the text. Verdict: approve.

## Scope of Change
- Files changed: 26 yml files under `dbt_project/models/marts/` (+~950 / -3), 27 generated ODCS contracts under `dbt_project/contracts/` (+263, description lines only, from `python -m models.odcs --write`), plus this review file
- Areas touched: dbt_project (yml docs only)
- Commits (plus a contracts regeneration commit): e1faa4d1f docs(dbt): describe every column of marts models a-l
- Range reviewed: `1a2c433e4..e1faa4d1f`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | read on the head commit before merge (no code they build changed) |
| PR conventions | read before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. No keys, tokens or credentialed URLs in the diff.
- Fabricated data in a served path: clean. Only descriptions; no numbers are served.
- Personal data: clean. No real person is named. The `data_center_comment` text states the "First L." rule and that nothing is served for a possible minor.
- Destructive data changes: clean. No SQL, table or cache changes.

## Strengths
- The descriptions come from the SQL and the upstream loaders and prompts. Where the code leaves a value unknown, the text says so instead of guessing (for example, always-null `fips_code` and `effective_date`, and the undocumented `vote_percent` scale).
- Columns were added only to non-enforced models, so no contract changes and the nightly incremental run rebuilds nothing.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Some AI-extracted fields (`leg_type`, `amount_type`, `org_type`) are described as free text, because no allowed list exists in code. A future prompt-schema enum would let the docs list values.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `docs/4185-marts-a-l`; body says `Refs #4185` (shared issue, 4 workers) |
| Conventional Commits | Pass | `docs(dbt): …` with co-author trailer |
| No fabricated data | Pass | Scan clean |
| New Python in `packages/` | n/a | No Python |
| dbt for transformations | n/a | No SQL change |
| Naming / Keys / Calendar years | n/a | No model, key or type change |
| Docs | Pass | The yml descriptions are the governed docs for #4185 |
| Tests | n/a | No behaviour change; no tests added or removed, per the issue |

## Test Coverage
The first CI run failed Backend Tests at `python -m models.odcs --check`: the generated ODCS contracts carry the column descriptions, so they were stale. They were regenerated with `python -m models.odcs --write`. Locally, `--check` now passes and `pytest packages/datamodels/tests` passes (38 tests). `dbt parse` was run locally (offline profile, dbt 1.12.8, postgres adapter 1.11.0) and passed with no errors. A manifest check confirmed 0 blank model or column descriptions in the 136-model share. The warehouse isn't reachable from the cloud session, so `dbt ls --select <model>+` was not run; it isn't needed, because no SQL changed.

## Verdict
Approve. Merge once the required checks are green.
