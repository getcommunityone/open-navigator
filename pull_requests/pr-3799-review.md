---
pr: 3799
branch: fix/3748-restrict-item-stance
title: "fix(data): stop labeling praise for tighter data center rules as support"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve
---

# PR Review: fix(data): stop labeling praise for tighter data center rules as support

## Summary
Praise for a rule that restricts data centers was served as `stance_bucket = for`, and the home map labeled that quote "Spoke for." The served side is now the side on data centers. On a restricting item, for or against is kept only when the speaker's own quote says that side; otherwise it is null and the card shows no side. The same side feeds the meeting's speaker counts. The Denison and Brandon quotes were checked against the captions, the regression test covers that shape, and the local rebuild plus the home map agree. Verdict: approve.

## Scope of Change
- Files changed: 7 (+233 / -17)
- Areas touched: dbt_project, web_docs, tests
- Commits: `f4e87975a` fix(data): stop labeling praise for tighter data center rules as support
- Range reviewed: `269d975b7187da69acc4993df2219a8b4d7ae374..f4e87975aa779afd5e47078f0cbf797d746aca20`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | queued |
| Documentation Build (Docusaurus) | queued |
| Backend Tests (Python) | queued |
| API Types (OpenAPI -> TypeScript) | queued |
| PR conventions | not reported yet |

Required checks had not finished when this review was written. Merge waits on them.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The diff has no keys, passwords, tokens, or cookies. The pre-commit secret scan passed.
- Fabricated data: clean. No civic number is hard-coded in a served path. The test quotes are the real served sentences named in the issue, used only as fixtures.
- Personal data: clean. Served names stay "First L." The test uses the slug `speaker_resident`. The transcript check on the issue leaves off the speakers' full names and street addresses.
- Destructive data: clean. No `data/cache/` deletion, no locked relation, no `+` select. The local rebuild was `dbt run --select data_center_meeting_position data_center_public_comment` only.

## Strengths
- One macro, `data_center_side_on_centers`, is the side the quote mart and the meeting counts both use, so the chip and the count cannot drift.
- Question and neutral, and any item that is not a restriction, keep the extraction's stance.
- The regression test includes the three counted "for" quotes and the cases where the words do state a side.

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
| Issue first | Yes | Branch `fix/3748-restrict-item-stance`. PR says `Closes #3748`. Issue has Problem, Done when, Contract, Read first. Claim comment posted before edits. |
| Conventional Commits | Yes | `fix(data): stop labeling praise for tighter data center rules as support` |
| No fabricated data | Yes | Scan above. |
| New Python in `packages/` | Yes | No new `scripts/` file. The test lives under `tests/db/`. |
| dbt for transformations | Yes | The side rule is SQL in a dbt macro. |
| Naming | Yes | No `dim_` / `fact_` names. `state_code` and `state` stay on the comment mart. |
| Keys | Yes | No new columns. Existing primary and foreign keys are unchanged. |
| Calendar years | Yes | No year column touched. |
| Scope label matches filter | Yes | No filter or label change. |
| Match evidence on filtered tiles | Yes | No search tile change. |
| Docs | Yes | `web_docs/docs/development/data-center-who-spoke-up.md` states the new meaning of `stance_bucket`. `schema.yml` says the same. |
| Telemetry and logging | Yes | No new route or script. |
| Tests | Yes | `tests/db/test_data_center_public_comment_restrict_3748.py` fails if the Denison shape is still `for`. |
| Shared libraries | Yes | No `packages/` change. |
| UX: home numbers card | Yes | KPI rows are untouched. |
| Trends are shares | Yes | No trend claim. |
| Privacy | Yes | Scan above. |

## Test Coverage
- `pytest tests/db/test_data_center_public_comment_restrict_3748.py tests/db/test_data_center_public_comment_speaker_id_3003.py`: 2 passed after formatting.
- `ruff check` on those files passed; `ruff format` applied.
- Local `dbt run --select data_center_meeting_position data_center_public_comment` (no `+`): both tables built. `dbt ls --select <model>+` was not run; `+` selects are off-limits while locked relations are in the graph.
- Warehouse: the three counted "for" quotes are null. Denison is 0 speakers for and 0 against. Brandon is 0 for and 1 against.
- API: `GET /api/data-centers/positions?per_state=3` does not return the Denison or Brandon praise as for.
- Browser: on `http://127.0.0.1:5173/`, keyboard focus on Texas shows Red Oak, Christopher V., "And to be clear, I'm against the data center." The card HTML has no "Spoke for" chip and does not contain the Denison praise.

## Verdict
approve. Required CI was still queued. Merge only after Frontend Build, Documentation Build, Backend Tests, API Types, and PR conventions are green.
