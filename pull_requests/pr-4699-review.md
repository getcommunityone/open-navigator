---
pr: 4699
branch: fix/4678-small-town-wrong-place
title: "fix(meetings): apply YT overrides and fix 4 small-town placements (#4678)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm reviewer)
head_sha: ea25ba929dc57c22e97b59a58e7cfbd05339782a
verdict: approve-with-nits
---

# PR Review: fix(meetings): apply YT overrides and fix 4 small-town placements (#4678)

## Summary
Wires `int_youtube__attribution_override` (including `NULL` unattributed citizen-media overrides, preserving `state_code` and `state`) into the `documents` leg of `int_recorded_meeting.sql` ahead of `source_place_correction`, catalog, and name matches (columns and grain unchanged). Adds 7 verified rows to `source_place_correction.csv` for the 4 single-government places (`miami_4847988`, `alpha_1700971`, `arkansas_city_0501990`, `montezuma_0851690`), adds 2 missing channel-wide rows to `youtube_channel_attribution_override.csv` (`lowell_0541720`, `montezuma_08083`), intentionally skips the 3 mixed channels (`rose_city_4863200`, `lake_city_4840472`, `freedom_4027850`) to keep `#4678` open without guessing, adds `assert_recorded_meeting_small_town_4678.sql`, and updates `_intermediate.yml` and `trend-measures.md`. Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 6 (+111 / -17, excluding review file)
- Areas touched: dbt_project / web_docs
- Commits: `ea25ba929` fix(meetings): apply YT overrides and fix 4 small-town placements (#4678)

## CI Status
| Check | Status |
|---|---|
| Trusted author / PR conventions / CI - Build & Test / CodeQL | Must be green on latest commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean (placements verified against titles/warehouse; 3 mixed channels and 50 NULL-channel Montezuma `place_transcribed_meeting` rows left honestly for per-video overrides rather than guessed).
- **Personal data / Privacy and data ethics:** clean.
- **Nonprofit and neutral:** clean.
- **Destructive or bulky data changes:** clean.

## Strengths
- Confirmed `int_youtube__attribution_override` carries a unique index on `video_id`, preventing join fan-out in `int_recorded_meeting`.
- Properly preserves `NULL` `jurisdiction_id` for unattributed citizen-media overrides with their reviewed `state_code` and `state` (all 5 Perry, MI rows verified `MI` / `Michigan` / `NULL`).
- Scoped `doc_source` checks in `assert_recorded_meeting_small_town_4678.sql` plus a global `r.jurisdiction_id is distinct from o.jurisdiction_id` invariant.
- Rightly uses `Refs #4678` so the 3 mixed channels and 50 NULL-channel Montezuma `place_transcribed_meeting` rows remain tracked without wiping 36 real Freedom, OK meetings.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- Live `dev` warehouse rebuild (`hosting.dbt_guard`): **resolved** (counts and tests below).

### 🔵 Nits / suggestions (Minor)
- `dbt_project/models/intermediate/int_recorded_meeting.sql:155-156`: using `coalesce(yo.state_code, d.state_code)` would guard against any future override row with a null `state_code` (existing rows verified non-null).
- `gold.place_transcribed_meeting`: `50` `montezuma_0851690` rows remain because `bronze.bronze_event_youtube.channel_id` is `NULL` (already `montezuma_08083` in `int_recorded_meeting`); recorded on `#4678` for per-video overrides.
- `assert_place_platform_meeting_not_a_listed_meeting`: 2 unrelated stale rows tracked in `#4696` (`lenoir_3737760` `J_sBXRsFv1Y`, `rosemount_2755726` `iuDGmoX2Lms`).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/4678-small-town-wrong-place` (slug 22 chars <= 40); `Refs #4678`; Jira Attributes table (`CORE` / `CORE-4.1`) |
| Conventional Commits | Yes | `fix(meetings): ...` |
| dbt for transformations | Yes | Pure dbt seed/model/test change |
| Docs | Yes | Updates `_intermediate.yml` and `web_docs/docs/development/trend-measures.md` |
| Tests | Yes | Live `dev` build & assertions passed (below) |
| Author trust | Yes | `jcbowyer` |

## Test Coverage (Live `dev` warehouse via `hosting.dbt_guard`)
- `seeds.source_place_correction` (`INSERT 9`): 5/5 schema tests **PASS**.
- `seeds.youtube_channel_attribution_override` (`INSERT 5682`): loaded cleanly.
- `intermediate.int_youtube__attribution_override` (`SELECT 27294 in 1.91s`): `assert_youtube_attribution_override_applied` **PASS**.
- `intermediate.int_recorded_meeting` (`SELECT 355947 in 371.55s`): `hammond_1732499 -> 0`, `miami_4847988 -> 0` (`north_miami_1249450: 740`), `alpha_1700971 -> 0` (`phillipsburg_3458350: 150`), `arkansas_city_0501990 -> 0` (`lowell_0541720: 137`), `montezuma_0851690 -> 0` (`montezuma_08083: 455`). `0` rows disagree with `int_youtube__attribution_override`.
- `gold.recorded_meeting_year` (`INSERT 0 13526 in 46.13s`) & `gold.place_transcribed_meeting` (`INSERT 0 54231 in 46.32s`): `PASS=38 WARN=0 ERROR=1` (`assert_recorded_meeting_small_town_4678`, `_4669`, `_4660`, `source_placed_names_place`, `topic_meetings_within_recorded`, `school_district_with_meetings_has_county`, `no_double_count_openpublica` all **PASS**; the 1 failure is the 2 unrelated `#4696` rows in `place_platform_meeting`).

## Verdict
**approve-with-nits** — Live `dev` verification complete; ready to squash-merge once CI is green on the latest commit.
