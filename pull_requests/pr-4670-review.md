---
pr: 4670
branch: fix/4658-town-lists-all-sources
title: "fix(meetings): town lists show placed 2025-on meetings from every transcript source"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: data-dbt-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: fix(meetings): town lists show placed 2025-on meetings from every transcript source

## Summary
The town page's 2025-on meeting list (`place_transcribed_meeting`) took a meeting only if its video was in the YouTube
catalog, so placed meetings from other transcript sources (mostly LocalView) never reached their town. It now reads
`int_recorded_meeting` too, keeps the YouTube catalog's place for any video in that catalog, and lists a meeting placed
only by its transcript source when its title names its own place. In the local warehouse the list grows from 39,294 to
53,590 meetings with none of the 39,294 dropped or moved, all 42 tests pass and the build takes 36 seconds. The
reviewer's one Important and three Minor findings were verified and fixed on the branch. Approve with nits.

## Scope of Change
- Files changed: 6 (+about 230 / -54, excluding generated ODCS contracts and review files)
- Areas touched: dbt_project, web_docs
- Commits:
  - d549f3bb9 fix(meetings): town lists show placed 2025-on meetings from every transcript source
  - c0d711383 docs(meetings): point the Hammond exclusion at its own issue #4669
  - 11d64b956 docs(pr-4670): auto-write rubric review [skip review]
  - (this commit) fix(meetings): review fixes for #4670
- Range reviewed: `merge-base(origin/main)..HEAD`

## CI Status
| Check | Status |
|---|---|
| Documentation Build | pass on c0d711383 |
| PR conventions (linked issue) | pass |
| Trusted author | pass |
| CodeQL | pass |
| Backend Tests | pending at review time; re-read on the new head before merge |
| Frontend Build | pending at review time; no frontend change |
| API Types | pending at review time; no API change |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. No keys, tokens or credentialed URLs in added lines.
- Fabricated data: clean. No numbers are served from code; the model lists real meeting rows. Counts in comments and
  docs are measurements, dated 2026-12-18.
- Personal data and privacy: clean. Meeting titles, dates, places and recording links of public meetings only; no
  speaker names, no transcript text.
- Nonprofit and neutral: not touched.
- Destructive or bulky data changes: clean. A dbt table rebuild of a serving model; nothing deleted, no raw files.

## Strengths
- Measured before and after against the old logic: 0 of 39,294 listed meetings dropped or moved.
- Found and blocked a real wrong-town problem before it shipped (New Brunswick NJ listed Linden, Edison and Middlesex
  College meetings) and a wrong-state one (Hammond IL, #4669).
- Reads the expensive YouTube catalog view once: the build went from 38 minutes to 36 seconds.
- A singular test (`assert_place_transcribed_meeting_source_placed_names_place`) fails if a source-placed meeting doesn't
  name its place or Hammond IL is listed.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- **Fixed on the branch.** `place_transcribed_meeting.sql`, header and `openpublica_listed`: the reason given for leaving
  Open Publica meetings out ("the Open Publica leg already lists them") was wrong for the town page, which calls
  `/api/meetings` with `jurisdiction_id` and no `include_openpublica` (`TownFrontPage.tsx:275`). Verified: the town page
  lists them in its own section (`TownSections.tsx:78`, `OpenPublicaMeetingsSection`), so keeping them out still avoids
  a double listing. The comments, schema description and docs page now name that section. Correction dated on #4658.

### 🔵 Nits / suggestions (Minor)
- **Fixed.** `recorded_all` title CASE: a NULL catalog title fell to `else c.title` (NULL) and dropped a row whose YouTube
  title names a meeting. Now `coalesce(c.title, '')`.
- **Fixed.** A place name that strips to an empty string would make `position('' in title)` pass every title. The gate
  and the test now require a name of 3 letters or more.
- **Fixed.** A video in the YouTube catalog bypassed the title gate even when `int_recorded_meeting` placed it in another
  government. Verified on data: after #4668 the recorded catalog placed 190 such videos elsewhere (84 would have
  dropped, 106 moved). Now the YouTube catalog's place wins for its videos (reviewed overrides, #526, the place the topic
  maps use), and the bypass needs the two places to agree.
- `source_place_known_wrong` hard-codes one `jurisdiction_id` (Hammond IL). Acceptable as a stopgap, named in the model
  and the docs; #4669 replaces it with a correction in `int_recorded_meeting`.
- One meeting can appear twice when it was uploaded under two video ids (New Brunswick Environmental Commission,
  2026-06-09). Same grain as before this PR (one row per video); not filed.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `fix/4658-…`, `Closes #4658`; issue has all four parts; follow-up #4669 filed under CORE-4.1 |
| Conventional Commits | yes | co-author trailer on agent commits |
| No fabricated data | yes | scan clean |
| New Python in `packages/` | n/a | no Python |
| dbt for transformations | yes | all logic in the dbt model |
| Naming | yes | `state_code` and `state` both kept; no dim/fact names |
| Keys | yes | PK `video_id`, FK `jurisdiction_id` -> `jurisdictions`, contract enforced |
| Calendar years | n/a | `meeting_date` is a date |
| Scope label matches filter | n/a | no UI change |
| Match evidence on filtered tiles | n/a | no filter leg changed |
| Docs | yes | `web_docs/docs/development/whats-new-recent-meetings.md` updated |
| Telemetry and logging | n/a | |
| Tests | yes | new singular test; existing 41 schema and singular tests pass |
| Shared libraries | n/a | |

## Test Coverage
- `python -m hosting.dbt_guard -- build --select place_transcribed_meeting place_platform_meeting`: PASS=42, ERROR=0;
  `place_transcribed_meeting` 53,590 rows in 36 s.
- Old-logic comparison (local warehouse): 39,294 old rows, 0 dropped, 0 moved; 53,590 rows, 53,590 distinct `video_id`.
- `GET /api/meetings?jurisdiction_id=new_brunswick_3451210&sort=recent` on the local API: 107 New Brunswick meetings,
  no other town's.
- `python -m models.odcs --check`: 212 contracts current.
- `dbt ls --select place_transcribed_meeting+`: `place_platform_meeting` only, rebuilt and tested.
- Not run locally: the docs build (passed in CI) and the frontend and API checks (nothing changed there).

## Verdict
approve-with-nits. Merge when Backend Tests, Frontend Build and API Types are green on the new head.
