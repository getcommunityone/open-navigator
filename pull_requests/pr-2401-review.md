---
pr: 2401
branch: fix/2400-drill-state-colours
title: "fix(maps): colour a drilled data-centers state from the national speaker counts"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: coordinator (the authoring agent, following .claude/commands/pr-review.md; no reviewer subagent was available in this session)
head_sha: 4de413d25e9f6cf7bd97d4f701079070fec729b6
verdict: approve-with-nits
---

# PR Review: fix(maps): colour a drilled data-centers state from the national speaker counts

## Summary

The PR fixes #2400. A state coloured on the national data-centers map (from `data_center_meeting_position` speakers via
`/api/data-centers/positions` → `by_state`) was blank when drilled, because the drilled map reads
`/api/topics/100001/places`, whose sides were empty. The API now returns `by_place` for a state: the same rows and the
same caption-shape fallback, grouped per government. `TopicCountyMap` uses those counts on the data-centers state map.
When no town can carry the state's sides, the map shows the towns and a note with the state-wide split, with chrome on
or off. A state with nothing on record no longer drills from the national map. All required CI checks are green and
the local checks pass. Verdict: approve-with-nits. The remaining gap is that the name match has not been checked
against live data, because this session has no database.

## Scope of Change

- Files changed: 10 (+717 / -15, excluding this review file)
- Areas touched: api, tests, web_app, web_docs
- Commits:
  - a5b437b fix(maps): colour a drilled data-centers state from the national speaker counts
  - 4de413d fix(api): a failed by_place match never fails the positions totals
  - (2b7f0b9, d374477: the bot's automated review file)
- Range reviewed: `32de14d..4de413d`

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | success |
| Documentation Build (Docusaurus) | success |
| Backend Tests (Python) | success |
| API Types (OpenAPI -> TypeScript) | success |
| PR conventions (linked issue) | success |
| CodeQL / Analyze | success |
| Docker Build Test | skipped (no Docker files changed; not required) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. No keys, tokens or credentialed URLs in the diff.
- Fabricated data in a served path: clean. Every count on the map comes from `by_place` / `by_state`. A place with no
  match keeps its zeros. When the state's sides can't be placed, the note quotes the real `by_state` row, and nothing
  is spread over towns. The "6 against, 9 for" figures appear only in tests (as stand-ins) and in the doc paragraph,
  where they are the live figures from the issue's report.
- Personal data / privacy: clean. The API serves aggregate counts per government only, with no speaker identities.
- Destructive or bulky data changes: clean. No dbt, warehouse or `data/cache/` changes.

## Strengths

- `by_place` is built from the same mart rows as `by_state`, and `pick_position_places` uses the same per-state
  fallback rule as `merge_caption_speakers_by_state`, so the two levels cannot drift apart. A test checks that the
  places sum to the state's counts on both paths.
- The government match uses the `/places` name rule, including its regex and tie-break, and a test pins the regex
  fragments against `topics._TOPIC_PLACES_YOY_SQL`. That way the merge ids line up.
- Units are never mixed. A v1 state whose rows hold meeting readings keeps them. A v4 state switches to speakers only
  where its published readings colour nothing, and then hides the Compare menu, so the key and the colours describe
  the same counts.
- A failure of the extra queries degrades to an empty `by_place` and never fails the totals (tested).
- The one-layer rule (#2233) is kept: the unplaced case shows the towns layer and a note, never an empty comments
  layer. The note uses the existing `note` path, so it renders off-chrome (home page). This is tested with
  `renderToStaticMarkup` for chrome on and off.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None verified.

### 🔵 Nits / suggestions (Minor)

1. `api/routes/data_centers.py` (`_by_place_sql`): the name-match SQL is a copy of the `/places` matcher in
   `api/routes/topics.py`, not a shared builder. The test catches regex drift but not tie-break drift, such as the
   `/places` matcher's `topic_place_meeting` preference, which this copy leaves out so it doesn't depend on that table.
   Where two drawable jurisdictions share a normalised name, the two queries could in rare cases pick different ids,
   and that place would then not take colour. A follow-up could extract one shared CTE builder. Verified by reading
   both queries.
2. `web_app/src/lib/api.types.ts` was not regenerated locally (`export_openapi.py` needs `passlib`, which is missing in
   this environment). The front end uses a hand-written `DataCenterPositionPlace` type, and CI's API Types job passed.
3. `tests/test_api_data_center_positions.py` (`_place`): `dict(...)` triggers ruff C408. This matches the existing
   helpers in the same file (`_totals`, `_quote`, `_state`), so it was left consistent.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/2400-drill-state-colours`; body says `Closes #2400`; the issue has all four parts |
| Conventional Commits | Yes | `fix(maps): …`, `fix(api): …`, with co-author trailers |
| No fabricated data | Yes | See scans |
| New Python in `packages/` | n/a | API route change only; nothing in `scripts/` |
| dbt for transformations | Yes | Read-only aggregation of existing marts in the API, the same pattern as `POSITION_BY_STATE_SQL`; no new transformation |
| Naming | Yes | `state_code`; no `dim_`/`fact_` names |
| Keys | n/a | No model changes |
| Calendar years | n/a | |
| Scope label matches filter | Yes | The map, its note and the request all use the drilled state |
| Match evidence on filtered tiles | n/a | |
| Docs | Yes | Dated paragraph in `web_docs/docs/guides/data-stories.md` |
| Telemetry and logging | Yes | `positions.by_place` span attribute; loguru warnings when a query degrades |
| Tests | Yes | New pytest (10) and vitest (17) tests; the drilled-colour markup test fails without the merge |
| Shared libraries | n/a | Nothing in `packages/` |

## Test Coverage

- Local: `pytest tests/test_api_data_center_positions.py tests/test_api_data_center_drill.py` 46 passed;
  `pytest tests/test_api_data_center_*.py tests/test_api_topic*.py` 433 passed, 27 skipped (before the second commit);
  `npx tsc --noEmit -p .` clean; `npx vitest run src/components/stance src/components/home` 61 files / 391 tests
  passed; eslint on touched files 0 errors (pre-existing react-refresh warnings only); ruff shows no new rule
  violations apart from nit 3.
- Not testable here: the real Alabama rows. There is no database in this session, so these are unverified: the live
  `by_place` row count, how many meetings fail the name match, and whether those rows sum to the 6 against / 9 for of
  `by_state`. The drill gate in `StoryStatesMap` is covered through the pure `stateHasRecord`, not through a click,
  because the repo has no DOM test environment.

## Verdict

**approve-with-nits.** Nothing blocks. After merge, check `GET /api/data-centers/positions?state=AL` → `by_place`
against live data to confirm that the name match places Alabama's speakers.
