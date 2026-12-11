---
pr: 3246
branch: fix/3229-place-and-turn-temp
title: "fix(dbt): place LocalView meeting reads where the topic maps do; meeting_reading_turn builds under the temp limit"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: data-dbt-specialist subagent (read-only) and coordinator
verdict: approve
---

# PR Review: fix(dbt): place LocalView meeting reads where the topic maps do; meeting_reading_turn builds under the temp limit

## Summary
The PR does two things. It adds a third place source to `meeting_reading`: the topic maps' own place (the `topic_transcript_link` state and name), used only when exactly one government in that state has the name. And it materializes `meeting_reading_turn`'s `cut` CTE, so turns are no longer hashed together with their meeting's word arrays, which is what wrote more than 5 GB of temp. The local build passed (47/47). All 315 reads are now placed, and `meeting_reading_turn` built 169,132 rows in 387 s. Run on the same places, the turn output is byte-identical to the old build on all 149,367 old rows. The reviewer's one Important finding was that the placement test compared only the state; it was fixed before this review was written. Verdict: approve.

## Scope of Change
- Files changed: 6 (+148 / -25, excluding this review)
- Areas touched: dbt_project, web_docs
- Commits: 91239101e fix(dbt): place LocalView meeting reads where the topic maps do, and build meeting_reading_turn under the temp limit (#3229); fe095a4df docs(web_docs): meeting_reading_turn build result under the temp limit (#3229); c25d535f1 test(dbt): the placement test also checks the county map's government (#3229); plus merges of origin/main and the bot review
- Range reviewed: `8aecf30e2..655ce0436`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at writing |
| Documentation Build | pending at writing |
| Backend Tests | pending at writing |
| API Types | pending at writing |
| PR conventions | pending at writing |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. No served constants. Every number in the doc and PR comes from local warehouse runs on 2026-12-11.
- Personal data: clean. The privacy filter's output is unchanged for unchanged inputs. In newly placed meetings, the meeting's own government now feeds the allowlist and roster, as it already does for every placed meeting. 12 official turns in one Tuscaloosa council meeting gain a confirmed roster name, and no turn becomes less private than the rule allows.
- Destructive data changes: clean. Only dbt models are rebuilt, and `temp_file_limit` is untouched.

## Strengths
- The place sources have a documented order, and source 3 refuses to guess: an ambiguous name leaves the meeting null.
- The source GEOID (LocalView `st_fips`, the YouTube catalog id) was checked against every one of the 89 new placements, and all agree.
- The privacy check covers every column of every old row, not only a sample.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- Fixed in c25d535f1. `tests/assert_meeting_reading_placed_where_topic_maps_are.sql` compared only `state_code`, so a wrong government in the right state would pass. It now also compares `jurisdiction_id` with the government `topic_place_meeting` draws the video on. The test passes; I checked on the warehouse that 230 videos are compared and 0 differ.
### 🔵 Nits / suggestions (Minor)
- The test's `link` CTE took `min(state_code)`. It now requires a single state per video (fixed in the same commit).
- Videos with a state but no name, or with an ambiguous name, would warn permanently. That is acceptable at warn severity, and there are 0 today.
- Some new Alabama placements are other states' meetings (Montgomery County, Indiana; Jackson County, Michigan). This is by design: they follow the topic maps, and #3008 tracks moving them.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/3229-...`, `Closes #3229`, the issue has all four parts; follow-ups #3232 and #3233 opened |
| Conventional Commits | Yes | With co-author trailer |
| No fabricated data | Yes | |
| New Python in packages/ | n/a | |
| dbt for transformations | Yes | |
| Naming | Yes | `state_code` and `state` both kept |
| Keys | Yes | PK (video_id, prompt_version) and FK unchanged; ODCS regenerated |
| Docs | Yes | meeting-reading-tables.md updated |
| Tests | Yes | New placement test; existing privacy tests pass |

## Test Coverage
- Named dbt build: PASS=47 WARN=0 ERROR=0. The placement test was re-run after the fix and passes.
- `dbt ls --select meeting_reading+ meeting_reading_turn+`: the only downstream models are meeting_reading_side, meeting_reading_vote, meeting_reading_turn and topic_place_reading, all of them in the build.
- Privacy diff on all old rows (CSV export, every column) for the restructure alone and for the full build.

## Verdict
Approve. Merge when the required CI is green.
