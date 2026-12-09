---
title: Stable meeting ids for event_meeting
description: Why event_meeting_id is no longer the bronze analysis id, how new meetings get an id, and how child tables find their meeting (#2691).
---

# Stable meeting ids for event_meeting

Decision of 2026-12-08, issue [#2691](https://github.com/getcommunityone/open-navigator/issues/2691).

## What went wrong

`gold.event_meeting` used the bronze analysis id (`bronze.bronze_events_analysis_ai.id`) as its primary key, and every
child table (`event_decision`, `event_person`, `event_place`, `event_topic`, `event_bill`, `event_financial_item`,
`event_uncontested_item`, `event_organization`) copied that id into `analysis_id`.

Bronze ids are serial numbers, and they are not stable. After bronze was dropped in late November
([Bronze schema rebuild plan](bronze-rebuild-plan-2026-11-30.md)), `bronze_events_analysis_ai` was replayed from the
analysis cache and given new ids. Gold kept the old ones. On 2026-12-08:

- None of gold's 7,637 meetings had the same id as its analysis in bronze. 5,265 gold ids were not in bronze at all,
  and 2,372 pointed at a different video (id 4359 was RuJxS6JlkUw in gold and BxcDRyEMwCA in bronze).
- `event_meeting` is append-only, so the first reused id stopped every build. No new meeting reached the site after
  2026-11-24.
- A child row built from the new ids could pass its foreign key while pointing at the wrong meeting, because the id
  existed in gold for another video. Eight `event_decision` rows did this (three on 2026-11-29, five on 2026-12-08).

Rebuilding gold from bronze was rejected. Bronze had 6,021 meetings against gold's 7,637, so a rebuild would have
dropped 2,232 served meetings and cascaded into about 30 tables that depend on them.

## The rule now

- **The video is the stable key.** A video keeps the `event_meeting_id` it was first given.
- **New videos get new ids.** A video new to `event_meeting` gets `max(event_meeting_id) + n`, so an id can never
  collide. A re-analysis of a video that is already there adds no second row; its child rows attach to the existing
  meeting.
- **Children go through the video.** `intermediate.int_event_meeting_key` maps each bronze analysis id to its meeting
  (bronze id → video → `event_meeting_id`). Its grain is one row per bronze analysis whose video has a meeting, and its
  primary key is `analysis_source_id`. The children take `analysis_id` from it and never copy a bronze id.
- Rows from before 2026-12-08 keep their old ids. They are consistent with their own child rows.

## Not covered yet

Other models still assume `event_meeting_id` equals the bronze analysis id, for example `public_comment`,
`meeting_browse`, `job_claim`, `data_center_decision`, `data_center_meeting_position`, `decision_company_mention`,
`mdm_bridge_event_analysis`, and the API's meeting provenance lookup ([Analysis provenance](analysis-provenance.md)).
They are tracked in [#2695](https://github.com/getcommunityone/open-navigator/issues/2695).
