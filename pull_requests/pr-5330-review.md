---
pr: 5330
branch: chore/5305-cap-and-version-meeting-body-jev
title: "chore(llm): require spending cap and version Jev meeting body fallback (#5305)"
author: getcommunityone agent session (auto-5305)
reviewed_at: 2026-12-25
reviewer: claude-cli
verdict: approve-with-nits
---

# PR Review: chore(llm): require spending cap and version Jev meeting body fallback (#5305)

## Summary
This PR makes two changes to the Jev meeting-body fallback. First, `classify_meeting_body --apply` now refuses to run without a positive `--max-usd` cap. The check is made twice: in `_parse_args`, which exits through `argparse`, and in `run_classify`, which raises `ValueError`. Second, the `meeting_body_type` mart only accepts Jev predictions whose `question_version` matches `jev_body_type_question_version`. A prediction made under older question wording therefore no longer fills `body_type`. The logic is correct and the staging model already exposes `question_version`. The dbt unit tests are updated consistently, and a new unit case covers the stale-version row. I found no blocking issues. The nits are a `nan`/`inf` hole in the cap check, a hash that is hard-coded in several places, and one check I could not run here.

## Scope of Change
- Files changed: 5 (+88 / -18)
  - `dbt_project/models/marts/meeting_body_type.sql`
  - `dbt_project/models/marts/_schema_meeting_body_type.yml`
  - `packages/llm/src/llm/typesafe/classify_meeting_body.py`
  - `packages/llm/tests/test_classify_meeting_body.py`
  - `web_docs/docs/development/meeting-body-filter.md`
- Areas touched: dbt_project, packages (llm), web_docs
- Commits: `1bf575584 chore(llm): require spending cap and version Jev meeting body fallback (#5305)`
- Range reviewed: `origin/main...HEAD` (merge base with `main`, then `1bf575584`)

## CI Status
| Check | Status |
|---|---|
| Frontend Build / Documentation Build / Backend Tests / API Types / PR conventions | Not read from GitHub in this session. Check them on `1bf575584` before merging. |
| Local pytest, `dbt unit-test`, `dbt ls` | Not run. AGENTS.md says no whole suites here, and the sandbox refused Python and dbt invocations. |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. The `2f41705cb516` and `old000000000` strings are question-wording hashes and test fixtures, not credentials.
- **Fabricated data in a served path:** clean. The Jev fallback fills `body_type` (a meeting-body category), not a figure. The 0.7 floor and the version default are configuration. The stale-version fixture lives in the dbt unit test only.
- **Personal data / privacy:** clean. The change touches no names, speakers, or sensitive traits. The meeting-body classification does not tie any trait to a person.
- **Nonprofit and neutral:** clean. The docs addition is neutral. The page is about a meeting-body filter, not legislation, candidates, or religion, so the "For information and research only" line is not required.
- **Destructive or bulky data changes:** clean. Nothing deletes data. The mart now fills fewer rows from Jev, and only rows classified under old wording are affected (see Finding 3).
- **Spending cap (AGENTS.md "GPU and paid compute" / "Every request to spend shows the budget"):** the change tightens a paid-call path, since `--apply` is now impossible without an explicit dollar cap. The nan/inf gap in Finding 1 is the one way around it.
- **Content safety:** the model reads meeting transcript excerpts and writes a category from a fixed label list, so it surfaces no third-party text or media. No new filter is needed.

## Strengths
- The cap is enforced at two layers. The CLI fails fast with `p.error`, and the library function raises `ValueError` before any DB or Jev call. The tests check that `client.calls == []` and `store.saved == []` on rejection.
- Dry run and `--calibrate` still work without `--max-usd`, and `test_dry_run_and_calibrate_allow_missing_max_usd` covers this.
- The version gate fails closed. A changed question wording cannot silently serve answers calibrated for the old wording.
- The dbt unit tests were updated consistently:
  - Every `stg_jev__meeting_body` fixture row now carries `question_version`. Without it the column would be null and the new filter would drop every row.
  - A `jev_old_ver` row has confidence 0.99 and a non-null type but a stale version. It is expected to stay null, so the test isolates the version gate.
  - The description and expected rows match.
- The docs page was updated in the same PR, as AGENTS.md "Docs with the change" requires. It names the var, the default, and the calibrate-before-serving workflow.
- `stg_jev__meeting_body` is `unique` on `video_id` and `not_null` on `question_version`. The re-classify upsert overwrites `question_version`, so the new inline join cannot duplicate meeting rows.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
1. **`--max-usd nan` and `inf` bypass the new cap.** The check is at `classify_meeting_body.py:297` and again at `:442`: `args.max_usd is None or args.max_usd <= 0`. `argparse type=float` accepts `nan` and `inf`.
   - `nan <= 0` is `False`, so validation passes.
   - The stop condition at `:347` (`spent_usd >= max_usd`) is then always `False` for `nan`, so the run has no cap.
   - `inf` is also never reached, so the run is uncapped in practice.
   - This is a typo-level risk rather than an attack, but the whole point of the PR is "no paid run without a real cap". Verified by reading both call sites, not by execution.
   - Fix: validate with `math.isfinite(x) and x > 0`, in one shared helper used by both layers. Add `nan` and `inf` cases to the parametrized tests.

### 🔵 Nits / suggestions (Minor)
2. **The question-version hash is hard-coded in four places.** It appears as the SQL default in `meeting_body_type.sql`, in the unit-test fixtures, in the docs page, and in the model description.
   - `test_dbt_meeting_body_type_filters_jev_question_version` asserts that `mod.QUESTION_VERSION in sql`, which guards the SQL default.
   - Nothing guards the dbt unit-test fixtures. The unit tests use the literal `2f41705cb516` and rely on the SQL default, so after a question edit the fixtures drift quietly.
   - The failure is safe: the fallback yields nothing and the Python test fails first. Still, consider reading the version from one place, for example a `dbt_project.yml` var that the Python test also reads.
3. **Serving impact of the version gate.** Existing `bronze_meeting_body_jev` rows that were classified under any other `question_version` stop filling `body_type` in the next dbt run.
   - That is the intended behavior.
   - The PR does not say how many rows change. A one-line before/after count of `body_source = 'jev'` rows in the PR body would help. Say so if it is not measured.
4. **The validation is duplicated.** The same condition sits in `_parse_args` and `run_classify`. Both are intentional (CLI exit versus library `ValueError`), but a shared `_require_cap(max_usd)` helper would remove the drift risk, especially once Finding 1 is fixed.
5. **The test reads a SQL file by path.** `test_dbt_meeting_body_type_filters_jev_question_version` uses `parents[3] / "dbt_project" / ...`. It is a reasonable guard but couples a package test to the repo layout. If `packages/llm` tests ever run from an installed wheel, the test will break. It is fine today.
6. **The `--max-usd` help text exceeds the usual line width** in `classify_meeting_body.py`. Run `ruff format` on the changed file. This is untested here, since `ruff` was not run.
7. **The new docs paragraph says "(#5305)" inline.** Issue numbers in the page body are fine, but the page is a design doc, so a dated line may age better than the number.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Likely | Branch `chore/5305-...` and the commit message cite #5305. I did not open the issue or the PR body to confirm `Closes #5305` and the four parts. |
| Conventional Commits | Pass | `chore(llm): ...` with the co-author trailer on the agent commit. |
| No fabricated data | Pass | No served figures were added. |
| New Python in `packages/` | Pass | The edit is in `packages/llm`, and nothing new went into `scripts/`. |
| dbt for transformations | Pass | The version filter is in the mart SQL. No SQL logic moved to Python. |
| Naming | Pass | No `dim_`/`fact_` names. `state_code` and `state` remain on the mart. |
| Keys | Pass | The mart's primary key (`video_id`) is unchanged. The staging model is unique on `video_id`. |
| Docs | Pass | `web_docs/docs/development/meeting-body-filter.md` was updated in the same PR. It is kebab-case, and I did not check its frontmatter. |
| Telemetry and logging | Pass | `loguru` is used. The dry-run message was updated. |
| Tests | Pass with nits | Cap validation (CLI and library), the dry-run/calibrate escape, the dbt unit case, and the SQL-has-version guard are all covered. The nan/inf case is not (Finding 1). |
| Shared libraries | Not verified | `packages/llm` tests for this module need to run in CI. The change is limited to a CLI module, so dependents are unlikely to be affected. |

## Test Coverage
- **Added:**
  - `test_apply_cli_requires_positive_max_usd` covers `--apply` alone, `0`, and `-1`.
  - `test_run_classify_requires_positive_max_usd_on_apply` covers `None`, `0.0`, and `-0.5`, and asserts no client calls and no saved rows.
  - `test_dry_run_and_calibrate_allow_missing_max_usd` covers the escape hatch.
  - `test_dbt_meeting_body_type_filters_jev_question_version` guards the SQL default.
  - The dbt unit test `meeting_body_type_jev_fallback_only_when_null_and_confident` gained a stale-version case. Its `expect` row is correct, because the Jev left join returns null when the version does not match.
  - The sibling unit test `meeting_body_type_picks_the_best_source` also has the new `question_version` column in its fixtures. Without it the Jev rows would no longer match, though the expectation there is that deterministic sources win anyway.
- **Existing tests updated:** all three existing `--apply` tests now pass `--max-usd 1.0`, so they stay green.
- **Not covered:** `nan`/`inf` caps (Finding 1). A `jev_body_type_question_version` override var is not exercised by any dbt unit test.
- **Not run:** I ran no pytest, `dbt unit-test`, or `ruff` locally. The sandbox blocked Python and dbt invocations, and AGENTS.md limits whole-suite runs. I also did not execute `QUESTION_VERSION`, so the match between the SQL default and the Python hash is confirmed only through the new test, which CI must run. Please confirm `pytest packages/llm/tests/test_classify_meeting_body.py` and `dbt unit-test --select meeting_body_type` are green before merging.

## Verdict
**approve-with-nits.** Nothing blocks the merge. The main thing worth fixing before or soon after is Finding 1 (`nan`/`inf` slip past the new spending cap), a small change in one helper plus two parametrize cases. Before the merge, check that the required CI checks are green on `1bf575584`, and that the `packages/llm` tests and the `meeting_body_type` dbt unit tests pass.

---
_Follow-up applied in next commit on this branch: added `_is_valid_cap` using `math.isfinite` to reject `nan`/`inf` caps in both `_parse_args` and `run_classify`, with parametrized tests._
