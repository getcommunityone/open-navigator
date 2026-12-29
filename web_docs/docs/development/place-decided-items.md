---
title: Decided items on place pages
description: How meeting_decision_item enriches Pass 2 votes with dollar amounts, locations and organizations by code only (#3354).
---

# Decided items on place pages

**Issue:** [#3354](https://github.com/getcommunityone/open-navigator/issues/3354) · **Epic:** MAP · **Story:** MAP-5.1

Every place's Meetings page (`/jurisdiction/{jurisdiction_id}/meetings`) shows a **Decided items** section built from
`public.meeting_decision_item` and served by `GET /api/places/{jurisdiction_id}/decisions?filter=all|close`.

## Data contract: `meeting_decision_item`

- **Grain:** one row per decided agenda item `(video_id, item_id)` from `meeting_reading_vote` with a known
  `jurisdiction_id`, excluding school-board recordings (`int_school_board_recording`).
- **PK:** `meeting_decision_item_id = md5(video_id || '|' || item_id)`.
- **FKs:** `(video_id, item_id)` → `meeting_reading_vote`, `jurisdiction_id` → `jurisdictions`,
  `topic_id` → `civicsearch_topic`.
- **Code only (no paid model):**
  - `amount_usd`: largest dollar figure matched by regex (`$52 million`, `$497,000`, `$75,592.38`, `$250K`) in the item
    title, falling back to the item's served turn window (`meeting_reading_turn`).
  - `location_text`: deduplicated `place`, `road_address` and `project` mentions from `meeting_reading_mention` in the
    item's turn window (`[start_turn_no, next_turn_no)`).
  - `businesses`: deduplicated `organization` mentions from `meeting_reading_mention` in the item's turn window.
  - `location_lat` / `location_lon`: exact lowercase match only against `event_place_geocoded` rows with
    `geocode_status = 'ok'` in the same city and state; `null` when unmatched (never guessed).
  - `is_split`: `true` when `nays > 0`.

## Privacy and neutrality

- Reads only privacy-filtered `meeting_reading_turn` and `meeting_reading_mention`: flagged turns, student turns and
  resident house numbers spoken by `public`/`unknown` speakers are already removed upstream.
- `mention_kind = 'person'` is never placed in `businesses[]`.
- School-board recordings (`int_school_board_recording`) are excluded.
- `PlaceDecisionsList` displays the `NEUTRAL_LINE` from `web_app/src/utils/neutralLine.ts` word for word and uses plain,
  measured labels (`Passed 4–0`, `Failed 1–2`, `Close and failed`).
- `GET /api/places/{jurisdiction_id}/decisions` passes titles, locations and organizations through serve-time privacy
  redaction (`api/privacy_redaction.py`, #5419): private applicants appear as `"First L."` and home addresses (plus their
  coordinates) are omitted, while public officials and business or public-place addresses stay unchanged.

## API

`GET /api/places/{jurisdiction_id}/decisions?filter=all|close&limit=50`

Returns `{ jurisdiction_id, filter, items, total, close_count }`, newest `meeting_date` first. Each item carries the
contract columns plus `video_url`, `topic_query_id` and `topic_title`.
`topic_title` is `civicsearch_topic.name` (#4876).

## Deferred follow-ups

- Batch Census geocoder lookup for unmatched free-text street addresses (kept out of dbt).
- Adding a KPI row to the home numbers card (awaits owner decision per `AGENTS.md` #2630 / #3316).
