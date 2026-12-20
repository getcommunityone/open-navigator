---
pr: 4840
branch: fix/4810-santa-clara-ypsilanti
title: "fix(meetings): route LocalView Santa Clara and Ypsilanti Township meetings (#4810)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: reviewer (read-only swarm agent)
verdict: approve-with-nits
---

# PR Review: fix(meetings): route LocalView Santa Clara and Ypsilanti Township meetings (#4810)

## Summary
Adds `('localview', 'CA', 'Santa Clarita') -> santa_clara_0669084` to `source_place_correction.csv` (+1), adds channel-wide `UCu73ZXEpzlx-clzs0Cg-6UQ -> ypsilanti_charter_2616189160` to `youtube_channel_attribution_override.csv` (+1), wires `localview_override` into `int_recorded_meeting.sql` via `intermediate.int_localview_youtube_video_channels`, updates `_intermediate.yml` and `web_docs/docs/development/youtube-channel-rules.md` (documenting the `Next Door Radio` civic-uploader exception), and adds `assert_recorded_meeting_santa_clara_ypsilanti_4810.sql`. Refs #4810.

## Scans
- **Secrets / Fabricated data / Neutrality / Privacy / Destructive changes / Owner gates:** Clean. Purely deterministic attribution fixes, regression test, and docs.
- **Conventions & sync:** Clean. `intermediate.int_localview_youtube_video_channels` direct reference matches `int_events_localview.sql:124` and `int_youtube__events.sql:65`. Branch `fix/4810-santa-clara-ypsilanti` (slug 21 chars), `Refs #4810`, Jira Attributes table (`CORE` / `CORE-4.1` / `SCRUM-2852`), `jcbowyer` (`Trusted author` passed), docs updated in same PR, no overlap with open PRs `#4761`/`#4763`/`#4833`/`#4834`/`#4835`/`#4836`.

## Verification
- Full diff, `int_localview_youtube_video_channels` repo pattern, issue #4810, and open PR list inspected directly.
- Author reported: `cd dbt_project && dbt parse --quiet` exit 0 and read-only `dev` projections (`santa_clarita_0669088`: `489 -> 0`, `santa_clara_0669084`: `128 -> 617`, `ypsilanti_2689140`: `492 -> 205`, `ypsilanti_charter_2616189160`: `0 -> 287`).
- Live `dev` `hosting.dbt_guard` build (`task-933`) is queued behind external `pid 445983`; wait for green CI and live counts before closing `#4810`.

## Findings

### Blocking
None.

### Should fix
- `dbt_project/models/intermediate/int_recorded_meeting.sql`: **Fixed before merge** — replaced `coalesce(vo.state_code, cd.state_code)` with `case when vo.video_id is not null then vo.state_code else cd.state_code end` in both the `state_code` projection and `state_names` join so an unattributed per-video override never leaks the channel-wide override's state.

### Nits
- `dbt_project/tests/assert_recorded_meeting_santa_clara_ypsilanti_4810.sql`: **Fixed before merge** — added `ypsilanti_city_holds_township_in_place_transcribed_meeting` check mirroring the Santa Clarita serving check.
