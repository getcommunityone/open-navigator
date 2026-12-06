---
pr: 2062
branch: fix/1603-home-official-action-filter-scope
title: "fix(home): filter per-state official_action counts by site and strength on meeting-mentions"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: research subagent (read-only) and coordinator
verdict: approve
---

# PR Review: fix(home): filter per-state official_action counts by site and strength on meeting-mentions

## Summary
PR #2062 resolves #1603 so the home states map's officials'-action bands, hover lines, and data table never disagree with an active `site_id` or `strength` filter on `/api/data-centers/meeting-mentions`.

- **API (`api/routes/data_centers.py`):** Adds `official_action_for_meetings` and `official_action_against_meetings` to `DataCenterMeetingMentionStateCount` (`counts.by_state`) via `build_lean_by_state_query`, aggregating over the exact same filtered `(state_code, video_id)` set as `build_mention_by_state_query` (honouring `site_id`, `strength`, and `exclude_no_item`, and reading `official_action` defensively via `to_jsonb(l) ->> 'official_action'`).
- **Frontend (`web_app/src/components/home/`):** Adds `byStateHasOfficialActionFields` and `resolveStateOfficialAction` in `storyColors.ts` and wires them into `StoryStatesMap.tsx` so filtered `byState` official-action counts always win over unfiltered `positions` (`stance`) counts — including zeroing states filtered out of `byState` and empty `byState = []` — while preserving fallback compatibility when non-empty `byState` omits those fields.
- **Types & Docs:** Regenerates `web_app/src/lib/api.types.ts` and updates `web_docs/docs/development/data-center-meeting-lean.md`.

An initial rubric review identified one Blocking render crash (`as T` cast omitting `meetings: 0` and required `StanceCounts` fields for states present only in `byState`), one Should-fix scope leak on empty `byState = []`, and test-coverage nits. All three were fixed and regression-tested in `8aa30284`. Verdict: **approve**.

## Scope of Change
- Files changed: 7 non-generated (+313 / -10), plus generated `web_app/src/lib/api.types.ts` (+12 / -0) and this review file
- Areas touched: api / tests / web_app / web_docs
- Commits:
  - `ad0f4880` fix(home): filter per-state official_action counts by site and strength on meeting-mentions
  - `e495827f` docs(pr-2062): auto-write rubric review [skip review]
  - `8aa30284` fix(home): populate synthetic stance row via makeEmpty and handle empty byState
- Range reviewed: `9b3ab093..8aa30284` (`origin/main..HEAD`, excluding this review file)

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass on `ad0f4880` (re-verify on `8aa30284` after push) |
| Documentation Build (Docusaurus) | pass on `ad0f4880` (re-verify on `8aa30284` after push) |
| Backend Tests (Python) | pass on `ad0f4880` (re-verify on `8aa30284` after push) |
| API Types (OpenAPI -> TypeScript) | pass on `ad0f4880` (re-verify on `8aa30284` after push) |
| PR conventions (linked issue) | pass on `ad0f4880` (re-verify on `8aa30284` after push) |
| Write `pull_requests/pr-N-review.md` | pass on `ad0f4880` |
| Docker Build Test | skipped (no Docker-relevant changes) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No credentials, tokens, API keys, `.env` values, or cookies.
- **Fabricated data:** clean. Every served count comes from `data_center_meeting_mention` joined to `data_center_meeting_lean` and defaults to `0` when absent or unavailable. Test fixtures and test-only TopoJSON geometry stay strictly in `tests/` and `*.test.ts(x)`.
- **Personal data / Privacy and data ethics (`AGENTS.md` #1080):** clean. Only per-state aggregate meeting counts are added; no private individuals, minors, sensitive traits, scraping, or logging changes.
- **Destructive or bulky data changes:** clean. No `data/cache/` deletions, no raw/parquet files, and no out-of-dbt schema changes.

## Strengths
- `build_lean_by_state_query` shares `_mention_where(None, None, site_id, strength, exclude_no_item)` and `DISTINCT m.state_code, m.video_id` with `build_mention_by_state_query`, joining on `data_center_meeting_lean.video_id` (enforced PK) so counts cannot fan out or drift from the state meeting totals.
- Reads `official_action` via `OFFICIAL_ACTION_COUNTS_SQL` (`to_jsonb(l) ->> 'official_action'`, the #1207 rule) and `_fetch_lean`, so older serving copies without the column or table degrade cleanly to `0`.
- `resolveStateOfficialAction` uses a typed `makeEmpty?: () => T` factory with zero type casts, and `StoryStatesMap` supplies `meetings: 0` plus zeroed `StanceCounts` matching `PositionStateCount`.
- Both unit tests and SSR render tests (`StoryStatesMap.officialAction.test.tsx`) exercise the filtered, synthetic-row, and empty-`byState` paths.

## Findings
### 🔴 Blocking (Critical)
- **Fixed on the branch (`8aa30284`):** `web_app/src/components/home/storyColors.ts:149-171` & `StoryStatesMap.tsx:435-443, 1015`.
  - Earlier commit `ad0f4880` cast a partial `{ official_action_* }` object via `as T` when a state existed in `byState` with `official_action_* > 0` but not in `stance`, leaving `meetings` and `speakers_*` `undefined` and causing `fmt(stanceCount(r.st, k))` to throw a `TypeError` in `StoryStatesMap.tsx:1015`.
  - Resolved by replacing the `as T` cast with a typed `makeEmpty?: () => T` factory populated from `StoryStatesMap` (`meetings: 0` and zeroed `StanceCounts`) and verified with an SSR render test in `StoryStatesMap.officialAction.test.tsx`.

### 🟡 Should fix (Important, non-blocking)
- **Fixed on the branch (`8aa30284`):** `web_app/src/components/home/storyColors.ts:133-140`.
  - Earlier commit `ad0f4880` returned `false` from `byStateHasOfficialActionFields([])`, leaking unfiltered national `stance` official-action counts into the table and hover line when a filter matched 0 meetings.
  - Resolved by treating `rows != null && rows.length === 0` as providing filtered (all-zero) official-action counts, verified in `storyColors.test.ts` and `StoryStatesMap.officialAction.test.tsx`.

### 🔵 Nits / suggestions (Minor)
None remaining. Both test-coverage nits (`StoryStatesMap` SSR render tests and backend `exclude_no_item` + `UndefinedTableError` assertions on `by_state`) were added in `8aa30284`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1603-home-official-action-filter-scope`, PR body says `Closes #1603`, issue #1603 has Problem, Done when, Contract, and Read first |
| Conventional Commits | Yes | Both authored commits use Conventional Commits with `Co-authored-by` trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | Yes | Route-local query helper in `api/routes/data_centers.py`; nothing added to `scripts/` |
| dbt for transformations | Yes | `data_center_meeting_lean` defines `official_action` and `excluded_no_item`; API only aggregates filtered counts |
| Naming | Yes | `state_code` and `state` preserved; no `dim_`/`fact_` names |
| Keys | Yes | No warehouse schema changes; joins on enforced PK `data_center_meeting_lean.video_id` |
| Calendar years | n/a | Not touched |
| Scope label matches filter | Yes | Filtered `by_state` official-action counts (including empty `[]` and absent states) move atomically with `meetings` |
| Match evidence on filtered tiles | n/a | Unchanged |
| Docs | Yes | `web_docs/docs/development/data-center-meeting-lean.md` updated in the same PR |
| Telemetry and logging | Yes | Query runs inside existing `data-centers.meeting-mentions.query` OTel span; `_fetch_lean` logs with `loguru` |
| Tests | Yes | Backend filtered query, `exclude_no_item`, and missing-table fallback tests; frontend helper unit tests and `StoryStatesMap` SSR render tests |
| Shared libraries | n/a | `packages/` untouched |

## Test Coverage
Run locally on `8aa30284`:
- `pytest -q tests/test_api_data_center_meeting_mentions.py tests/test_api_data_center_positions.py` -> **49 passed**
- `ruff check api/routes/data_centers.py tests/test_api_data_center_meeting_mentions.py` -> **clean on all changed lines** (13 pre-existing findings elsewhere in those files)
- `cd web_app && ./node_modules/.bin/tsc --noEmit` -> **pass**
- `cd web_app && ./node_modules/.bin/vitest run src/components/home/storyColors.test.ts src/components/home/StoryStatesMap.officialAction.test.tsx src/components/chart/ChartFrame.test.tsx` -> **19 passed** (3 files)
- `cd web_app && ./node_modules/.bin/eslint src/components/home/storyColors.ts src/components/home/storyColors.test.ts src/components/home/StoryStatesMap.officialAction.test.tsx --max-warnings 0` -> **pass** (0 errors, 0 warnings)

## Verdict
**approve.** All prior findings are fixed and verified locally. Push `8aa30284` plus this review file and squash-merge once all required CI checks are green on the final head commit.
