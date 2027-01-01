---
pr: 5980
branch: fix/5979-int-reason-speaker-cols
title: "fix(dbt): keep speaker_group internal in int_topic_place_reason_speaker view (#5979)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: research subagent (read-only)
verdict: approve-with-nits
---

# PR Review: fix(dbt): keep speaker_group internal in int_topic_place_reason_speaker view (#5979)

## Summary
PR #5980 fixes the PostgreSQL view column-shift regression introduced by PR #5969 in `intermediate.int_topic_place_reason_speaker` by replacing `select s.*,` in the `tagged` CTE with the 10 explicit columns from `side` (keeping `s.speaker_group` internal to the `CASE` and `WHERE` clauses), and updates the stale `voice` description and `accepted_values` test in `_schema_int_topic_place_reason.yml` to include `'official'`. Static inspection against pre-#5969 (`59502edd7~1`), `origin/main` (`d2e2b25e6`), downstream marts, and `_schema_side_reasons.yml` confirms the exact 23-column view signature is preserved and no downstream model reads `speaker_group` from the view. No blocking issues, neutrality/privacy/safety problems, or secret/fabricated-data risks were found. Verdict is `approve-with-nits`; wait for the still-pending GitHub checks (`Backend Tests (Python)`, `PR conventions`, and `CodeQL`) to finish green before merging.

## Scope of Change
- Files changed: 2 (+6 / -3, excluding generated files)
  - `dbt_project/models/intermediate/int_topic_place_reason_speaker.sql` (+2 / -1)
  - `dbt_project/models/intermediate/_schema_int_topic_place_reason.yml` (+4 / -2)
- Areas touched: `dbt_project`
- Commits: `eb4bffc6d` `fix(dbt): keep speaker_group internal in int_topic_place_reason_speaker view (#5979)`
- Range reviewed: `d2e2b25e6a630367a054d1f438e472bf58cb9e4e..eb4bffc6d6e7a0b9d094011aed707620e4267bc1` (`origin/main..HEAD`; merge base equals `origin/main`)

## CI Status
| Check | Status |
|---|---|
| CI - Build & Test / Detect Docker-relevant changes | pass (9s) |
| Trusted author / Trusted author | pass (6s) |
| PR conventions / Write pull_requests/pr-N-review.md | pass (4s) |
| CI - Build & Test / Frontend Build (TypeScript + Vite) | skipped |
| CI - Build & Test / Documentation Build (Docusaurus) | skipped |
| CI - Build & Test / API Types (OpenAPI -> TypeScript) | skipped |
| CI - Build & Test / Backend Tests (Python) | pending |
| PR conventions / PR conventions | pending |
| CodeQL / Analyze (actions) | pending |
| CodeQL / Analyze (javascript-typescript) | pending |
| CodeQL / Analyze (python) | pending |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean — diff contains only SQL column names and YAML description/enum values.
- **Fabricated data:** clean — no hard-coded figures, fixtures, or `api/` / `web_app/src/` changes.
- **Personal data & privacy:** clean — removing `speaker_group` from the view's projected columns restores the narrower 23-column surface; `speaker_label` and `speaker_display` remain governed by `meeting_reading_side`, and official vs. resident/applicant voices remain strictly separated.
- **Nonprofit and neutral:** clean — neutral factual labels (`'resident'`, `'applicant'`, `'official'`) and plain schema wording; takes no position and uses no loaded words.
- **Content safety:** clean — no third-party text, media, prompts, or safety filters added, surfaced, or weakened.
- **Destructive or bulky data changes:** clean — minimal 2-file text diff (+6 / -3); restores compatibility with PostgreSQL `CREATE OR REPLACE VIEW` rather than dropping/recreating the view.

## Strengths
- Minimal, surgical fix that preserves the exact 23-column order from pre-#5969 (`59502edd7~1`):
  1. `meeting_reading_side_id`, 2. `video_id`, 3. `speaker_label`, 4. `speaker_display`, 5. `video_url`, 6. `proposition_slug`, 7. `side`, 8. `state_code`, 9. `jurisdiction_name`, 10. `county_key`, 11. `reason_rank`, 12. `reason_kind`, 13. `reason_id`, 14. `evidence_quote_served`, 15. `evidence_start_seconds`, 16. `list_version`, 17. `cause`, 18. `moral_evaluation`, 19. `voice`, 20. `reason_key`, 21. `place_level`, 22. `place_key`, 23. `place_state`.
- Matches the 23 columns documented in `dbt_project/models/intermediate/_schema_int_topic_place_reason.yml` in the exact same order.
- Keeps `s.speaker_group` properly scoped inside `tagged` where it is used by `CASE` (`int_topic_place_reason_speaker.sql:50`) and `WHERE` (`int_topic_place_reason_speaker.sql:58-59`).
- Verified via `git grep` that no downstream SQL references `speaker_group` from `int_topic_place_reason_speaker` (`topic_place_reason.sql` mentions it only in a header comment on line 10; `topic_place_reason_person.sql` does not mention it at all).
- Follow-up scope addition (`voice` description and `accepted_values` update) was logged as a dated comment (`2027-01-01`) on issue #5979 without rewriting the original issue text.
- `voice` values `'resident'`, `'applicant'`, `'official'` match `topic_place_reason.voice` (`_schema_side_reasons.yml:322`), `topic_place_reason_person.voice` (`_schema_side_reasons.yml:451`), `web_docs/docs/development/side-reasons.md:67,126`, and the exhaustive `CASE` expression in `int_topic_place_reason_speaker.sql:49-53`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. **`dbt_project/models/intermediate/_schema_int_topic_place_reason.yml:64-67` — description branch order vs. SQL `CASE` order.**
   The description lists `'applicant'` before `'official'`, whereas `int_topic_place_reason_speaker.sql:49-53` checks `when s.speaker_group = 'official' then 'official'` before `when r.speaker_check = 'applicant_or_agent' then 'applicant'`. Verified against `_schema_side_reasons.yml:220-225` (`speaker_check` is `not_null` and limited to `['resident', 'applicant_or_agent', 'official_or_staff', 'unclear']`) and `int_topic_place_reason_speaker.sql:57-60`: the two conditions are mutually exclusive after the `WHERE` filter, so the logical result is identical. Optional cleanup: put `'official'` first in the description to mirror the SQL.
2. **Commit `eb4bffc6d` — no `Co-Authored-By` trailer.**
   Fine if human-authored; per the review rubric, add a co-author trailer on future commits authored by an agent.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/5979-int-reason-speaker-cols` matches `<type>/<issue>-<slug>`; PR body repeats Attributes (`Epic: READ`, `User story: READ-3.1`, `Jira: SCRUM-3480`) and includes `Closes #5979`; issue #5979 has Problem, Done when, Contract, Read first, claim comment, Jira sync (`SCRUM-3480`), and dated scope-update comment |
| Conventional Commits | Pass | `fix(dbt): keep speaker_group internal in int_topic_place_reason_speaker view (#5979)` (see Nit 2 regarding optional co-author trailer) |
| No fabricated data | Pass | Scan clean |
| New Python in `packages/` | N/A | No Python files changed |
| dbt for transformations | Pass | SQL view fix and schema test in `dbt_project/models/intermediate/` |
| Naming | Pass | No new columns or `dim_`/`fact_` names; existing column names preserved |
| Keys | Pass | Intermediate view keeps documented grain/key `(meeting_reading_side_id, reason_rank, place_level)` with existing `unique_combination_of_columns` test |
| Calendar years | N/A | No year columns touched |
| Scope label matches filter | N/A | No UI/API surface touched |
| Match evidence on filtered tiles | N/A | No UI/API surface touched |
| Docs | Pass | `web_docs/docs/development/side-reasons.md` already matches `voice` (`resident`, `applicant`, `official`) and does not reference `speaker_group`; no ODCS contract exists for this intermediate view |
| Telemetry and logging | N/A | No API/Python code touched |
| Tests | Pass | Existing `accepted_values` test on `int_topic_place_reason_speaker.voice` updated to `['resident', 'applicant', 'official']` to match `topic_place_reason` and the live view values |
| Shared libraries | N/A | No `packages/` files changed |

## Test Coverage
- **Checks verified directly (read-only static review):**
  - `git -C /home/developer/projects/on-jan1-reasons diff --stat origin/main..HEAD` confirms exactly 2 changed files (`+6 / -3`).
  - Column-by-column diff against pre-#5969 (`59502edd7~1`) confirms all 23 view columns match in name and position.
  - `git grep -n "int_topic_place_reason_speaker"` and `git grep -n "speaker_group" dbt_project/` confirm no downstream model (`topic_place_reason.sql`, `topic_place_reason_person.sql`) depends on `speaker_group` from this view.
  - `_schema_int_topic_place_reason.yml` `voice` description and `accepted_values: ['resident', 'applicant', 'official']` cross-checked against `_schema_side_reasons.yml`, `int_topic_place_reason_speaker.sql`, and `web_docs/docs/development/side-reasons.md`.
  - `git grep -n "int_topic_place_reason_speaker" dbt_project/contracts/` confirms no ODCS contract exists for this intermediate view.
- **Not re-run by this read-only reviewer:**
  - `dbt` / warehouse queries were not executed directly in this read-only review.
  - The PR description reports: `hosting.dbt_guard -- build --select int_topic_place_reason_speaker topic_place_reason topic_place_reason_person` (`PASS=39 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=39`), `python -m models.odcs --check --dbt-dir dbt_project` (`256 ODCS v3.1.0 contracts and their ODPS v1.0.0 data products are current and valid`), and local view voice counts `applicant=309`, `official=1336`, `resident=2839`.

## Verdict
`approve-with-nits` — the fix is minimal, exact, and preserves the 23-column view signature and `voice` contract cleanly. No code changes are required before merge; confirm the pending CI checks (`Backend Tests (Python)`, `PR conventions`, and `CodeQL`) pass before merging.
