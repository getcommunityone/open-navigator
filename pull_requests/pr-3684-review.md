---
pr: 3684
branch: fix/3682-decision-provenance-video
title: "fix(api): decision provenance resolves the analysis through the video"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator
head_sha: 9163e6a70a50ab10205de84bcdde0ccb3c5b695a
verdict: approve
---

# PR Review: fix(api): decision provenance resolves the analysis through the video

## Summary

`GET /api/decision/{event_decision_id}` no longer looks up `event_analysis_provenance` by `event_decision.analysis_id`. That column is the stable meeting id, and the provenance primary key is still the bronze analysis id. The footer now loads the preferred analysis of the decision's meeting video, the same order the meeting page uses. Response fields are unchanged. The warehouse was not rebuilt: the model SQL is comments only, and `event_youtube_with_jurisdiction` stays untouched. Verdict: approve.

## Scope of Change

- Files changed: 5 (+183 / -15)
- Areas touched: api, dbt_project (comments only), web_docs, tests
- Commits: `9163e6a70` fix(api): resolve decision provenance through the video
- Range reviewed: `dc041d505..9163e6a70`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | in progress at review time |
| Documentation Build | queued at review time |
| Backend Tests | in progress at review time |
| API Types | in progress at review time |
| PR conventions | in progress at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. Pre-commit secret and private-key hooks passed. The diff has no keys, passwords, tokens, or credentialed URLs.
- Fabricated data: clean. The new test uses a fixture decision and a fixture provenance row. The served path returns only columns from `event_analysis_provenance`, or the decision's own recorded model and time when that row is missing.
- Personal data: clean. No private-person fields.
- Destructive data changes: clean. No cache deletes, no warehouse DDL, no `CREATE OR REPLACE` of `event_youtube_with_jurisdiction`.

## Strengths

- The query matches the meeting page: `video_id = $1`, `ORDER BY is_preferred DESC, generated_at DESC NULLS LAST`, `LIMIT 1`.
- The regression test binds the lookup to `abc123` while `analysis_id` is 42, and fails if the SQL still filters on `analysis_id`.
- A missing provenance table still returns 200. A decision with no video does not query by the meeting id.
- The governed page names the real route and the video lookup. `web_app` is unchanged.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- Documents and parsed meeting records still join on `event_decision.analysis_id`. That is the stable meeting id, and it is outside this contract.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/3682-decision-provenance-video`. PR says `Closes #3682`. Issue has Problem, Done when, Contract, Read first. Story: CORE-3.3. Jira: SCRUM-2408. |
| Conventional Commits | Pass | `fix(api): …` |
| No fabricated data | Pass | Fixtures only |
| New Python in `packages/` | Pass | No new `scripts/` file |
| dbt for transformations | Pass | No new SQL logic. The mart query is unchanged. |
| Naming | Pass | No `dim_` / `fact_` |
| Keys | Pass | No new public columns |
| Calendar years | Pass | No year columns. Fixture dates stay dates. |
| Docs | Pass | `web_docs/docs/development/analysis-provenance.md` |
| Tests | Pass | The new test fails if provenance is still keyed by `analysis_id` |

## Test Coverage

Local: `pytest tests/test_api_decision_provenance.py tests/test_provenance_798.py tests/test_api_meeting_provenance.py` (15 passed). `ruff check tests/test_api_decision_provenance.py` passed. `dbt compile --select event_analysis_provenance` succeeded and the compiled SQL does not reference `event_youtube_with_jurisdiction`. The model was not run.

## Verdict

approve. Merge when required CI is green and the review rule is the only block. No warehouse rebuild.
