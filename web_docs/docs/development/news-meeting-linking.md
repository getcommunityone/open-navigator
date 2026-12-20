---
title: Linking news stories to meetings
sidebar_label: News-to-meeting linking
description: Matching rules, GDELT quote probe decision, and privacy limits for gold.news_meeting_link (#3038).
---

# Linking news stories to meetings

Design, probe findings, matching rules, and privacy boundaries for linking news coverage to the local
public meetings we hold. Issue: [#3038](https://github.com/getcommunityone/open-navigator/issues/3038)
(story `SRC-7.1`).

## Probe decision (2026-12-10)

A read-only 90-day GDELT GKG sample (360 files, ~4% of Sep 10 – Dec 9 2026; 353,032 rows, 6,051 US topic stories)
established:

- **Quote → meeting remark on GDELT is not worth building.** Of 2,087 quotes across 1,181 stories, a 6-word match
  in the same state within 0–21 days produced 1 real match and 3 false positives (common phrases); an 8-word match
  produced 0. Because of that result, `gdelt_gkg.py` continues to drop `V2Persons` and `Quotations`.
- **Article → meeting is workable** once filtered to local-government action headlines, non-DC stories, and the
  place/topic/date window.

## Current model: `gold.news_meeting_link`

Built in `dbt_project/models/marts/news_meeting_link.sql` (local `gold` only, **not** tagged `serving` until
local-paper feeds `#1683` and the API/UI `"In the news"` badge land).

- **Grain:** one row per `(news_item_id, video_id, topic_id)`.
- **Primary key:** `news_meeting_link_id = md5(news_item_id || '|' || video_id || '|' || topic_id::text)`.
- **Foreign keys:** `news_item_id` → `gold.news_item`, `jurisdiction_id` → `gold.jurisdictions`, `topic_id` →
  `civicsearch_topic` (dbt `relationships` test).
- **Deterministic match rule (`place_topic_action_14d`):**
  1. Same jurisdiction (`state_code` and case-insensitive `jurisdiction_name = j.name`).
  2. Same curated topic (`civicsearch_topic.query_id = news_place_topic_item.topic_slug`).
  3. Place explicitly named in the article headline (`named_in_title = true`).
  4. Headline names local-government action (`council`, `commission`, `board`, `vote`/`voted`, `ordinance`,
     `zoning`, `moratorium`, `hearing`, `approved`, `denied`, `resolution`, `budget`, or `planning`).
  5. Excludes Washington, DC (national politics noise).
  6. Article published **0 to 14 days** after `event_date` (`days_after_meeting between 0 and 14`).
  7. Excludes school board recordings (`NOT EXISTS` against `int_school_board_recording`).
  8. Tie-break per `(news_item_id, video_id, topic_id)` picks the highest `n_keyword_hits`, then earliest
     `start_seconds`.

## Verified read-only `dev` dry-run (2026-12-19)

Against the Dec 2–6 2026 GDELT slice (`3,365` rows in `gold.news_place_topic_item`):

- **12** matched rows (**9** distinct news stories, **7** distinct meetings, **0** duplicates, **0** school boards,
  **0** DC).
- Spot-checked **12 / 12** rows: Loudoun County VA data center denial, Fort Smith AR data centers & animal shelter
  waiver, Tulsa OK data center moratorium, San Diego CA bike lanes & short-term rentals, Ann Arbor MI unhoused bill
  of rights.

## Privacy and neutrality limits

- **Headline, outlet domain, URL, and date only.** No article body text is stored or displayed.
- **No private-person enrichment or profiling.** `news_meeting_link` links an article to a meeting recording and
  topic only — never tying news coverage to a private resident's name, faith, or identity.
- **Neutral wording.** Future UI badges say `"In the news"` with the article link and an `ⓘ` explaining the
  place/topic/action/14-day match rule, without endorsing the article or taking a position on the issue.
