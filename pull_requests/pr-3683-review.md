---
pr: 3683
branch: fix/2695-event-meeting-key-readers
title: "fix(dbt): resolve remaining meeting readers through the video"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator
head_sha: eafc93b406e1a30677a7f1c28376bcde64dc1d08
verdict: approve
---

# PR Review: fix(dbt): resolve remaining meeting readers through the video

## Summary

The readers named in #2695 no longer treat a bronze analysis id as `event_meeting_id`. They take the meeting from `int_event_meeting_key` (analysis id, then video, then the stable meeting), or they already join on `video_id`. The meeting page loads provenance for that video, preferred analysis first. Unit tests cover the case where the bronze id and the meeting id differ and the videos must match. The warehouse was not rebuilt, because `job_claim` reads `event_youtube_with_jurisdiction` and that view is share-locked while `topic_place_meeting` builds. The SQL is ready. Verdict: approve.

## Scope of Change

- Files changed: 22 (+517 / -79)
- Areas touched: dbt_project, api, web_docs, tests
- Commits: `eafc93b40` fix(dbt): resolve remaining meeting readers through the video
- Range reviewed: `acff60db9..eafc93b40`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |
| PR conventions | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. No keys, passwords, tokens, or credentialed URLs in the diff.
- Fabricated data: clean. Vote counts in the new unit tests are fixtures, not served defaults.
- Personal data: clean. No new private-person fields.
- Destructive data changes: clean. No cache deletes, no warehouse DDL, no `CREATE OR REPLACE` of `event_youtube_with_jurisdiction`.

## Strengths

- The join matches the contract: no new public names, and `int_event_meeting_key` is the bridge.
- Existing data-center and company-mention unit tests still pass, and new fixtures use a bronze id (9000) that is not the meeting id (50) with a different video on the decoy row.
- Meeting provenance is looked up with the video id. The API test fails if the query is still bound to `event_meeting_id`.
- `event-meeting-stable-ids.md` no longer lists these readers as uncovered.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `job_claim` relationships still cannot be observed on warehouse rows until the locked view is free. The staging column is null when a video has no meeting, and dbt's relationships test does not count nulls, so that gap is no longer a warning. That matches the issue's "no warnings" line. The count of claims with no meeting is no longer reported.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/2695-event-meeting-key-readers`. PR says `Closes #2695`. Issue has all four parts. |
| Conventional Commits | Pass | `fix(dbt): …` |
| No fabricated data | Pass | Fixtures only |
| New Python in `packages/` | Pass | No new `scripts/` file |
| dbt for transformations | Pass | SQL stays in dbt |
| Naming | Pass | No `dim_` / `fact_` |
| Keys | Pass | No new public columns |
| Calendar years | Pass | No new year columns. Fixture dates stay dates. |
| Docs | Pass | Governed pages updated. `web_app` untouched. |
| Tests | Pass | Unit tests would fail on the old id equality |

## Test Coverage

Local: `dbt compile` of the eight models; 13 unit tests passed (`public_comment`, `meeting_browse`, `data_center_decision` including the Open Publica case, `data_center_meeting_position` including the superseded-analysis and Open Publica cases, `decision_company_mention` including the existing passage cases, `stg_job_claim_ai`, `job_claim`, `mdm_bridge_event_analysis`); `pytest tests/test_api_meeting_provenance.py` (2 passed). `dbt ls` shows 35 models downstream of this set. They were not built. `dbt ls --select +topic_place_meeting +event_youtube_with_jurisdiction` does not list these readers as ancestors. `job_claim` still reads the locked view, and a `dbt run` would also run `publish_public_serving`.

## Verdict

approve. Merge when required CI is green. The warehouse rebuild waits on the `event_youtube_with_jurisdiction` share lock. Decision-page provenance is #3682, not this PR.
