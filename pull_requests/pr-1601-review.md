---
pr: 1601
branch: feat/1136-official-action-map-v2
title: "feat(stories): grey no-comment meetings show what officials did, no-item meetings can leave the maps, and cards name the related bill"
author: jcbowyer
reviewed_at: 2026-11-30
reviewer: general-purpose subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: grey no-comment meetings show what officials did, no-item meetings can leave the maps, and cards name the related bill

## Summary
The PR ports the uncommitted #1136 work onto current `main`.

- **dbt.** `data_center_meeting_lean` gains `excluded_no_item`, `official_action` and `dc_outcome_p`.
- **API.** The data-center API excludes no-item meetings when the column is served. It counts officials' action per government, per state and nationally, and adds `ai_official_action` and `related_bills` to each meeting passage.
- **Web.** The home states map bands no-speaker states by officials' action, using lighter tints and a note. Map cards name the related bill and say what officials did.

Tests, typecheck, build and a live check against the local warehouse pass. The reviewer found one Important issue, a latent totals inconsistency, and it was fixed on the branch. Two minor items remain and don't block, so the verdict is approve-with-nits.

## Scope of Change
- Files changed: 22 (about +915 / -59, excluding `api.types.ts`)
- Areas touched: api / web_app / web_docs / dbt_project / tests
- Commits: `26cff950` feat(stories): grey no-comment meetings show what officials did, no-item meetings can leave the maps, and cards name the related bill (#1136); then a follow-up fix(data-centers) commit that excludes no-item meetings from the supported/mixed/spoke totals, plus this review
- Range reviewed: `origin/main...feat/1136-official-action-map-v2`

## CI Status
| Check | Status |
|---|---|
| PR conventions | pass |
| Frontend Build, Documentation Build, Backend Tests, API Types | see the merge record on the PR (read before merge) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean. Every count comes from the marts. A missing table or column gives 0, an empty list or null, never a stand-in value. Test fixtures stay in tests.
- **Personal data:** clean. The bills are public records, and no speaker identity is added.
- **Destructive or bulky data changes:** clean. The dbt change only adds columns, and nothing is deleted.

## Strengths
- The new count columns are read through `to_jsonb(l) ->> '…'` (the #1207 rule), so older serving copies degrade to 0 instead of failing.
- The exclusion is gated in two places. In dbt it waits for full passage coverage (#1145). In the API it applies only when this database's mart has the column.
- `topic_upcoming.sql` and `topic_outcomes.py` on `main` already read `data_center_meeting_lean.excluded_no_item`; this PR makes the model define it.
- The field names were chosen so they don't clash with #1549's `official_for_meetings` (the officials' lean), and the rename is recorded on the issue.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- **Fixed on the branch:** `api/routes/data_centers.py` `LEAN_TOTALS_SQL`.
  - The problem: the totals didn't exclude `excluded_no_item` meetings from `public_for_meetings`, `public_mixed_meetings` and `public_spoke_meetings`. An excluded meeting can still carry a confident supported or mixed lean, so once #1145 lands the hero totals would have disagreed with the maps.
  - Verified by reading the mart rule: `excluded_no_item` requires `not is_public_against` and `not is_sided_against` only.
  - The fix: those three FILTERs now add `LEAN_NOT_EXCLUDED_SQL`. A test asserts this, and the local totals are unchanged (0 rows are excluded today).

### 🔵 Nits / suggestions (Minor)
- `web_app/src/components/home/StoryStatesMap.tsx`: the officials'-action bands divide national lean counts by the meetings count from `byState`.
  - Under a site or strength filter, the two may be filtered differently. The same was already true of the #1117 public-against tint.
  - The home map passes no site or strength filter today. `officialBands` caps at the state's boxes, so nothing overflows.
  - Worth aligning if a filtered home map is ever added.
- Tests: `fetch_related_bills` is tested through a fake connection only. Its SQL was checked live against the local `topic_legislation_bill` (Alabama: all 40 newest passages carry a bill), but there is no automated warehouse test.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/1136-…`, `Closes #1136`, and the issue has all four parts; the contract change is recorded on the issue (2026-11-30) |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | Yes | The new code is an API route helper under `api/routes/`; nothing goes in `scripts/` |
| dbt for transformations | Yes | The flags are defined in dbt; the API only counts them |
| Naming | Yes | `state_code` is used throughout; no `dim_`/`fact_` names |
| Keys | Yes | The model's PK is unchanged; the change only adds columns |
| Calendar years | n/a | |
| Scope label matches filter | Yes | No scope or label change |
| Match evidence on filtered tiles | Yes | Evidence is unchanged; `highlightSnippet` is still used |
| Docs | Yes | `web_docs/docs/development/data-center-meeting-lean.md` updated |
| Telemetry and logging | Yes | Span attributes `excludes_no_item` and `with_bills`; loguru warnings on fallbacks |
| Tests | Yes | New pytest and vitest cases for each behaviour |
| Shared libraries | n/a | `packages/` not touched |

## Test Coverage
- **pytest:** data-center mentions and positions, story map quotes, topic timeline and outcomes, and `api/tests`: 74 passed.
- **web_app:** `tsc --noEmit` is clean, vitest passes for stance/home/utils (944 tests), and `npm run build` is OK.
- **dbt:** `dbt compile --select data_center_meeting_lean` is OK. `dbt ls data_center_meeting_lean+` lists `topic_upcoming` and `trending_term*`, which only gain columns.
- **ruff:** clean on the new and changed lines. The remaining findings in `data_centers.py` predate this PR.
- **Live (local 5433):** officials' action is 36 for / 64 against nationally and 6 / 11 in Alabama; `excluded_no_item_meetings` is 0.

## Verdict
approve-with-nits. The Important finding is fixed on the branch. Merge once the required CI checks are green on the head commit.
