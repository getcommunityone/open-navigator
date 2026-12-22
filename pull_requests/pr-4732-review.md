---
pr: 4732
branch: fix/4678-mixed-channels-overrides
title: "fix(meetings): add 518 verified per-video overrides (#4678)"
author: hammond-4669
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm agent)
head_sha: 1d1b7dc6403846dc5623d985d87e281d4838a3dc
verdict: approve-with-nits
---

# PR Review: fix(meetings): add 518 verified per-video overrides (#4678)

## Summary
Adds `518` title-verified per-video rows to `dbt_project/seeds/youtube_channel_attribution_override.csv` (`91` NULL-channel `Montezuma County` CO rows to `montezuma_08083`, `304` from `freedom_4027850` channel, `105` from `lake_city_4840472` channel, `18` from `rose_city_4863200` channel) and adds the `doc_source`-scoped `montezuma_town_left_in_place_transcribed_meeting` assertion to `dbt_project/tests/assert_recorded_meeting_small_town_4678.sql` (`Refs #4678`).

## Scans
- **Secrets / Fabricated data / Neutrality / Destructive changes / Owner gates:** Clean. Seed override rows + singular test only.
- **Privacy and data ethics:** Clean. School-board recordings are attributed to their actual school-district `jurisdiction_id` so `int_school_board_recording` holds them out downstream; candidate forums and ambiguous/private titles are left untouched.
- **Data quality audit (all 518 added rows checked programmatically):** Clean. `0` malformed rows, `0` duplicate `video_id`s, `0` overlaps with `origin/main`, `0` non-`4678` tags, `0` redirects to `freedom_4027850` or `montezuma_0851690`, `0` suspicious org/school/city mismatches (only typo: `JnQ6tmHf5_8` `"Lake ViewCity"`).
- **Conventions & sync:** Clean. Branch `fix/4678-mixed-channels-overrides` (slug 24 chars), `Refs #4678`, Jira Attributes table (`CORE` / `CORE-4.1`), `jcbowyer`, no overlap with open PRs.

## Verification (Live `dev` warehouse via `hosting.dbt_guard`)
- `seeds.youtube_channel_attribution_override`: `6,200` rows (`520` tagged `4678`), `0` duplicate `video_id`s.
- `intermediate.int_youtube__attribution_override`: `27,822` rows.
- `gold.recorded_meeting_year`: `INSERT 0 13654 in 23.22s`.
- `gold.place_transcribed_meeting`: `INSERT 0 54479 in 23.45s` — `montezuma_0851690`: **`50 -> 0`**, `montezuma_08083`: **`29 -> 79`**.
- `intermediate.int_recorded_meeting` remaining wrong/mixed rows: `hammond_1732499: 0`, `miami_4847988: 0`, `alpha_1700971: 0`, `arkansas_city_0501990: 0`, `montezuma_0851690: 0`, `freedom_4027850: 357 -> 53`, `lake_city_4840472: 211 -> 106` (`5` ambiguous YT + `101` LocalView-only), `rose_city_4863200: 274 -> 256` (`185` Hospital/Medical/Appraisal/citizen + `71` LocalView-only).
- Assertions: `PASS=37 WARN=0 ERROR=0 SKIP=0` (`assert_recorded_meeting_small_town_4678`, `assert_recorded_meeting_hammond_in_4669`, `assert_recorded_meeting_places_same_named_cities_4660`, `assert_place_transcribed_meeting_source_placed_names_place`, `assert_place_platform_meeting_not_a_listed_meeting`, `assert_topic_meetings_within_recorded`, `assert_place_county_school_district_with_meetings_has_county`, `assert_topic_place_reading_no_double_count_openpublica` all **PASS**). Note: `on-run-end` hit a transient server-restart SSL disconnect at `16:03:03`; followed up with `dbt test --select assert_youtube_attribution_override_applied` to run `on-run-end` hooks cleanly.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- Remaining ambiguous / LocalView-only rows on the 3 mixed channels (`freedom_4027850`, `lake_city_4840472`, `rose_city_4863200`) are recorded on `#4678` (kept open via `Refs #4678`).

## Verdict
**approve-with-nits** — Live `dev` verification complete; ready to squash-merge once CI is green on the latest commit.
