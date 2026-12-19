---
pr: 4679
branch: fix/4669-hammond-in-placement
title: "fix(meetings): redirect Hammond, IN meetings from Hammond, IL"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm reviewer)
head_sha: 7acce261c2ab223289cbaa123a3cefa4d65cb8fa
verdict: approve-with-nits
---

# PR Review: fix(meetings): redirect Hammond, IN meetings from Hammond, IL

## Summary
Adds the contracted `source_place_correction` seed (PK: `document_source, state_code, jurisdiction_name`; FK: `jurisdiction_id` -> `jurisdictions`) redirecting `(localview, IL, Hammond)` and `(youtube_transcript_api, IL, Hammond)` to `hammond_1831000` (IN), adds the matching channel-wide `youtube_channel_attribution_override` row for `UCjR3TFszkP48sdFUK3IW0kA`, joins `source_place_correction` first in `int_recorded_meeting.sql` while keeping columns and grain unchanged, removes the temporary `source_place_known_wrong` stopgap in `place_transcribed_meeting.sql`, adds regression test `assert_recorded_meeting_hammond_in_4669.sql` (scoped to `doc_source` in `20b7b6c5d`), and updates `_intermediate.yml` and `trend-measures.md`. Wrong-state audit posted on #4669; 7 other places tracked in #4678 (`SCRUM-2801`), and stale `gold.event` override rows tracked in #4688 (`SCRUM-2806`). Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 9 (+148 / -17, excluding review file)
- Areas touched: dbt_project / web_docs
- Commits:
  - `1f432b625` fix(meetings): redirect Hammond, IN meetings from Hammond, IL (#4669)
  - `20b7b6c5d` test(meetings): scope Hammond IL place_transcribed_meeting assertion to doc_source (#4669)
  - `7acce261c` Merge remote-tracking branch 'origin/main' into fix/4669-hammond-in-placement

## CI Status
| Check | Status |
|---|---|
| Trusted author | Pass |
| PR conventions (`Write pull_requests/pr-N-review.md`, `linked issue`) | Pass |
| Frontend Build (TypeScript + Vite) | Pass on `7acce261c` (must pass on final commit before merge) |
| Documentation Build (Docusaurus) | Pass on `7acce261c` |
| Backend Tests (Python) | Pass on `7acce261c` |
| API Types (OpenAPI -> TypeScript) | Pass on `7acce261c` |
| CodeQL | Pass on `7acce261c` |
| Detect Docker-relevant changes | Pass on `7acce261c` |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean (live `dev` warehouse counts and audit table match #4669 evidence).
- **Personal data / Privacy and data ethics:** clean.
- **Nonprofit and neutral:** clean.
- **Destructive or bulky data changes:** clean (no table drops or data deletions; `gold.event` left untouched and tracked in #4688).

## Strengths
- Matches #4669's exact contract (`source_place_correction` PK/FK, `int_recorded_meeting` columns & grain unchanged).
- Channel-wide override in `youtube_channel_attribution_override.csv` keeps `event_youtube_with_jurisdiction` (view) and `place_transcribed_meeting` aligned with `int_recorded_meeting`.
- Removes the temporary `source_place_known_wrong` stopgap cleanly.
- Regression test `assert_recorded_meeting_hammond_in_4669.sql` is scoped to `doc_source` so genuine future Hammond, IL meetings will not false-fail.
- Thorough wrong-state audit recorded on #4669; out-of-scope follow-ups filed cleanly as #4678 and #4688 (`CORE-4.1`).

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- Previously flagged `assert_recorded_meeting_hammond_in_4669.sql:54-60` scoping: **resolved** in `20b7b6c5d`.
- Previously pending live `dev` rebuild: **resolved** via `hosting.dbt_guard` (counts below).

### 🔵 Nits / suggestions (Minor)
- `dbt_project/models/intermediate/int_recorded_meeting.sql:204-205`: `coalesce(j.state_name, m.state)` normalized 4,494 abbreviated `state` values to full state names and aligned 4 pre-existing cross-state rows (`state_code != j.state_code: 0`, `state != j.state_name: 0`).
- `assert_event_follows_youtube_override`: returned `1,079` stale LocalView `gold.event` rows (`1,078` pre-existing + `1` Hammond 2017 row); tracked in #4688 (`SCRUM-2806`).
- `assert_place_platform_meeting_not_a_listed_meeting`: returned `2` unrelated rows (`lenoir_3737760` `J_sBXRsFv1Y`, `rosemount_2755726` `iuDGmoX2Lms`) because `place_platform_meeting` was not included in the rebuild selector.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/4669-hammond-in-placement` (slug 20 chars <= 40); `Closes #4669`; Jira Attributes table (`CORE` / `CORE-4.1`) |
| Conventional Commits | Yes | Conventional Commit messages on all commits |
| Keys | Yes | `source_place_correction` declares PK (`unique_combination_of_columns`) and FK (`relationships` -> `jurisdictions`) |
| dbt for transformations | Yes | Pure dbt seed/model/test change; no Python SQL |
| Docs | Yes | Updates `_intermediate.yml` and `web_docs/docs/development/trend-measures.md` |
| Tests | Yes | Live `dev` build & assertions passed (see below) |
| Author trust | Yes | `jcbowyer` (`Trusted author` passed) |

## Test Coverage (Live `dev` warehouse via `hosting.dbt_guard`)
- `seeds.source_place_correction` (`INSERT 2`): all 5 schema tests passed (`unique_combination_of_columns`, `not_null`, `relationships`).
- `intermediate.int_youtube__attribution_override` (`SELECT 26900`): all 6 schema tests + `assert_youtube_attribution_override_applied` passed. All 4 Dec 2026 videos resolve to `('IN', 'hammond_1831000', 'Hammond')` in `gold.event_youtube_with_jurisdiction`.
- `intermediate.int_recorded_meeting` (`SELECT 355866 in 298.28s`): `hammond_1732499` `1,503 -> 0`, `hammond_1831000` `3 -> 1,506` (`300` from 2025 on). `state_code != j.state_code: 0`; `state != j.state_name: 0`.
- `gold.recorded_meeting_year` (`INSERT 0 13490 in 128.22s`): `hammond_1732499` `16 rows -> 0`; `hammond_1831000` `16 rows` (2011–2026, total `1,506`; 2025: `237`, 2026: `63`).
- `gold.place_transcribed_meeting` (`INSERT 0 54164 in 134.91s`): `hammond_1732499` `4 -> 0`; `hammond_1831000` `0 -> 290` (2025-01-02 to 2026-12-10).
- `PASS=37 WARN=0 ERROR=1`: `assert_recorded_meeting_hammond_in_4669`, `assert_recorded_meeting_places_same_named_cities_4660`, `assert_place_transcribed_meeting_source_placed_names_place`, `assert_topic_meetings_within_recorded`, `assert_place_county_school_district_with_meetings_has_county`, and `assert_topic_place_reading_no_double_count_openpublica` all **PASS**. The 1 error is `assert_place_platform_meeting_not_a_listed_meeting` (2 unrelated rows: `lenoir_3737760` `J_sBXRsFv1Y`, `rosemount_2755726` `iuDGmoX2Lms`, because `place_platform_meeting` was not rebuilt in this selector).

## Verdict
**approve-with-nits** — Live `dev` verification complete; ready to squash-merge once CI is green on the final commit.
