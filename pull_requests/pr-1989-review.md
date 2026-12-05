---
pr: 1989
branch: fix/1299-dc-position-preferred
title: "fix(dbt): filter data_center_meeting_position.dc_decisions to preferred analyses"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: subagent and coordinator
verdict: approve
---

# PR Review: fix(dbt): filter data_center_meeting_position.dc_decisions to preferred analyses

## Summary
Fixes latent vote-tile drift between `data_center_meeting_position` (`/api/data-centers/positions`) and `data_center_decision` (`/api/data-centers/vote-decisions`) by adding the `int_preferred_event_analysis` inner join to `data_center_meeting_position.dc_decisions`. Adds singular parity test `assert_dc_vote_sums_match_decisions`, regression dbt unit test `dc_meeting_position_excludes_superseded_analysis_votes`, updated docs, and regenerated ODCS contract `data_center_meeting_position.odcs.yaml`. Follow-up for filtering `data_center_meeting_position.meetings` and `public_comment` to preferred analyses is logged as #1992. Verdict: `approve`.

## Scope of Change
- Files changed: 5 (+109 / -12, excluding this review file)
- Areas touched: dbt_project / web_docs
- Commits:
  - `e71149a3` fix(dbt): filter data_center_meeting_position.dc_decisions to preferred analyses
  - `49158b71` docs(pr-1989): auto-write rubric review [skip review]
  - follow-up commit refreshing `data_center_meeting_position.odcs.yaml`, tightening `assert_dc_vote_sums_match_decisions.sql`, and updating this review
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| PR conventions | pass (re-running on updated head) |
| Documentation Build | pass (re-running on updated head) |
| Frontend Build | pass (re-running on updated head) |
| API Types | pass (re-running on updated head) |
| Backend Tests | re-running on updated head (`models.odcs --check` now passes locally) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean — no credentials, tokens, keys, or `.env` values.
- **Fabricated data in a served path:** clean — `api/` and `web_app/src/` are untouched; synthetic test rows live only inside a dbt `unit_tests:` fixture.
- **Personal data / Privacy and data ethics (#1080):** clean — meeting-level government vote tallies only.
- **Destructive or bulky data changes:** clean — no `data/cache/` deletions, no raw dumps, no out-of-dbt table changes.

## Strengths
- Exact rule parity between `data_center_meeting_position.dc_decisions` and `data_center_decision.contested` (`int_preferred_event_analysis`, latest extraction, `data_center_regex()`, whole-number tally guard).
- Includes both a dbt unit test proving superseded analyses are excluded and a singular warehouse test (`assert_dc_vote_sums_match_decisions`) checking per-state parity.
- Rebuilding `data_center_meeting_position` and `data_center_decision` verified 4 previously superseded rows were dropped and all remaining states match exactly.

## Findings
### 🔴 Blocking (Critical)
- ~~`dbt_project/contracts/data_center_meeting_position.odcs.yaml` was stale after updating `_schema_data_center_meeting_position.yml` description (`python -m models.odcs --check` failed).~~ **Fixed:** regenerated with `python -m models.odcs --write` and verified `python -m models.odcs --check` passes (132 ODCS contracts current and valid).

### 🟡 Should fix (Important, non-blocking)
- Out-of-scope follow-up logged as **#1992**: evaluate filtering `data_center_meeting_position.meetings` and `public_comment` / `int_data_center__public_comment` to `int_preferred_event_analysis`.

### 🔵 Nits / suggestions (Minor)
- ~~`dbt_project/tests/assert_dc_vote_sums_match_decisions.sql`: normalize `coalesce(nullif(state_code, ''), '')` in both CTEs and filter `pos` on `votes_for is not null or votes_against is not null` to match `/positions` directly.~~ **Fixed.**

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/1299-dc-position-preferred`, `Closes #1299`, issue has all 4 sections; follow-up logged as #1992 |
| Conventional Commits | Pass | Conventional Commit subjects with Co-authored-by trailer |
| No fabricated data | Pass | Scan clean |
| New Python in `packages/` | N/A | No Python added |
| dbt for transformations | Pass | Transformation and tests live in `dbt_project/` |
| Naming / Keys | Pass | `state_code` and `state` intact; PK/FK enforced; ODCS contract regenerated and valid |
| Calendar years | N/A | No bare calendar year columns touched |
| Scope label / Match evidence | N/A | No UI/API changes |
| Docs | Pass | Updated `web_docs/docs/development/data-center-who-spoke-up.md` |
| Telemetry and logging | N/A | No Python/React changes |
| Tests | Pass | dbt unit test, singular parity test, and `test_api_data_center_drill.py` all pass |
| Shared libraries | N/A | No `packages/` changes |

## Test Coverage
- `dbt ls --select data_center_meeting_position+` & `dbt ls --select data_center_decision+` verified before rebuilding.
- `dbt run --select data_center_meeting_position` and `dbt run --select data_center_decision` (no leading `+`).
- `dbt test --select data_center_meeting_position assert_dc_vote_sums_match_decisions` → all passed.
- `python -m models.odcs --check` → 132 ODCS contracts current and valid.
- `pytest tests/test_api_data_center_drill.py -q` → 11 passed.

## Verdict
`approve` — blocking ODCS contract finding fixed and verified, SQL nits applied, follow-up filed (#1992), ready to squash-merge once CI is green on the head commit.
