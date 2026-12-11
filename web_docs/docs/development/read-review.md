---
title: Read review
description: How the owner checks the Claude meeting reads (sides, votes, roles) on the admin review page, what is stored, the blind fifth, and how the accuracy gates G5, G7 and G8 read the results.
---

# Read review

Issue: [#3106](https://github.com/getcommunityone/open-navigator/issues/3106). The accuracy gates G5 (role), G7 (sides with quotes) and G8 (votes) in the [topic sentiment and diarization plan](topic-sentiment-diarization-plan.md) need labels a person confirmed. This page is where the owner makes them. It checks the Claude reads (#3042, loaded by #3076), not the Jev unit readings.

The routes are admin only (`/api/admin/read-review`, `api/routes/read_review.py`). Text and names show on this page only and are never served publicly.

## What is reviewed

One item at a time, in a fixed order. Each item shows the text, the two turns before it, the place and the date, and a link that opens the video at `start_seconds`. The date is the video's publish date, and place and date are blank where the warehouse has no jurisdiction for the video.

| Item kind | Set | Fields the owner checks |
| --- | --- | --- |
| `side` | all sides in `gold.meeting_reading_side` | `side` (for, against, asked_question, no_side, unclear), `speaker_group` (public, official, staff, unknown), `quote_supports_side` (yes, no) |
| `vote` | 100 votes from `gold.meeting_reading_vote`, stratified by `result` | `result` (passed, failed, continued, tabled, withdrawn, no_vote, unclear), `motion_by` (free text), `ayes_nays_correct` (yes, no) |
| `role` | 100 turns from `bronze.bronze_meeting_pass2_turn`, stratified by `role` | `role` (official, public, staff, unknown) |

Keys: **Y** right, **N** wrong (then pick the right value), **U** can't tell.

## Fixed samples

Votes and roles are sampled by md5 of `video_id || item_id` and `video_id || turn_id`, so the set does not shift between visits. Each stratum gets an equal share, and a small stratum is topped up from the others in md5 order. Roles are limited to the four real role values (parse artefacts such as `-` are left out). The set follows the warehouse: when a meeting is re-read and reloaded, items that no longer exist drop out of the set but their saved labels stay.

## The blind fifth

An item is blind when the first 32 bits of its md5 fall in the lowest fifth. For a blind item the API sends `ai_value: null`, the owner labels fresh, and the server compares the owner's value to the hidden AI value to set right or wrong. Progress reports blind agreement apart from the rest, because it is the measure a label that saw the AI answer cannot bias.

## What is stored

`bronze.bronze_read_label_review`, created on first use. One row per (`item_kind`, `item_id`, `field`), primary key on those three. Columns: `ai_value`, `owner_value`, `verdict` (right, wrong, unsure), `was_blind`, `seconds_on_item`, `prompt_version`, `reviewed_at`. Reviewing an item again overwrites its rows. `item_id` is `meeting_reading_side_id` for sides, `video_id:item_id` for votes and `video_id:turn_id` for roles.

## How the gates read it

Gates G5, G7 and G8 read `bronze_read_label_review`. Agreement for a field is `right / (right + wrong)`; `unsure` is left out. Use the blind rows (`was_blind`) for the headline number and report the rest next to it. Seconds per item are kept, and after 50 items the page shows the median.

## The page

Open it at `/admin/read-review?kind=side` (or `vote`, `role`). The link sits in the admin tab row ("Read review") and in the Settings admin list. The top shows Sides, Votes and Roles with reviewed of total.

- **Keys:** Y right, N wrong (then the choice buttons show: press 1 to 9 to pick, or type the value for `motion_by` and press Enter), U can't tell. Yes/no fields take the opposite value on N.
- **Blind items** show "Hidden — your answer" instead of the AI value and the choices straight away (no Y). Pick a value or press U.
- **Saving:** when every field has an answer the page saves and loads the next item. Seconds on the item run from when it is shown to the save.
- **Progress:** after 50 reviewed in a kind, the line adds the median seconds per item and agreement per field, with blind agreement listed apart.
- Place and date show "—" where the warehouse has none. When `/next` has nothing left the page says it is done.
