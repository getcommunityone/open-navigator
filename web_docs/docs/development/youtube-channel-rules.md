---
sidebar_position: 60
title: YouTube channel rules
description: Which YouTube channels count as a jurisdiction's own, and the decisions behind two edge cases.
---

# YouTube channel rules

API compliance audit (architecture, user flow, quota form answers): [YouTube API Services audit](../data-sources/youtube-api-audit.md).

A jurisdiction's YouTube channel enters the canonical table only when
`qualifies_for_bronze_jurisdiction_youtube` (`packages/scrapers/src/scrapers/discovery/youtube_channel_verification.py`)
accepts it. `rejection_reason_for_channel` names the first rule a channel fails. This page records decisions about
cases where more than one answer could be argued.

## Decisions (November 15, 2026, #322)

**A county channel that the county's own website links to qualifies without a meeting signal.** Example: "Walton
County Georgia Government", described as "News about services, programs and events". Channels classed
`county-general` normally need a meeting signal in their title or description. That check is skipped when the channel
was found through the jurisdiction's own website, or links back to it (ffe865a5, May 26). The owner kept that rule,
because the link itself shows the channel is the county's official one. A `county-general` channel with no such link
still needs a meeting signal.

**A town channel counts as the county's when the two cover the same area.** "Town of Nantucket" for the jurisdiction
"Nantucket County" is the county's own channel, not a city channel under the county, because the town and the county
of Nantucket are one area. `_looks_like_city_channel_for_county` returns false for it.

Tests: `tests/test_youtube_channel_purpose.py` and `tests/test_youtube_city_channel_remap.py`.

Revisit these if a linked `county-general` channel turns out to carry no meetings at all, or if another county shares
its area with a town that keeps a separate channel.

## A channel found through an embedded video (#772)

Some government sites embed their own meeting videos but never link the channel (Coffee County, AL, 2026-11-23: one
`/embed/<id>` iframe and no channel link). When a site's pages give no channel link, discovery takes the video ids
the pages embed or link (`/embed/<id>`, `watch?v=<id>`, `youtu.be/<id>`, `youtube-nocookie.com/embed/<id>`), asks
YouTube oEmbed which channel uploaded each one (`author_url`), and adds that channel as a candidate with
`discovery_method = 'website_embed'`.

- At most `YOUTUBE_EMBED_RESOLVE_MAX` videos are looked up per site (default 3; `0` turns the lookup off).
- Every oEmbed call goes through the VPN guard like any YouTube request (#488).
- A channel whose title names another government (a news station's or a neighbouring county's video on a county page)
  is left out by `title_names_other_government` (#514, #515), and the probe is recorded as `rejected_other_government`.
- `website_embed` is not `website_scrape`: an embed shows the site plays the video, not that the channel is the
  government's own. So the candidate is not promoted to primary on that alone; it needs the backlink or meeting
  signal any search hit needs.

Tests: `packages/scrapers/tests/test_youtube_channel_from_embeds_772.py`.

## Channels found through Open Publica and LocalView (#4738)

`packages/scrapers/src/scrapers/youtube/catalog_discovered_channels.py` adds government channels surfaced by Open Publica
meeting video IDs and LocalView's YouTube channel table into `bronze.bronze_events_channels`:

- `discovery_method = 'openpublica_video'` for channels resolved from Open Publica (`openpublica_youtube_channels.psv`
  and remaining Open Publica places via official YouTube Data API v3 `videos.list` + `channels.list`).
- `discovery_method = 'localview_catalog'` for channels resolved from LocalView (`localview_channels_not_in_catalog.psv`,
  with `in_localview = TRUE`).
- Every API call runs sequentially via `YouTubeKeyPool` and stops immediately on non-quota HTTP `403`/`429`.
- Non-government channels (local newspapers, music radio stations, empty non-government channels) are flagged
  `is_government = FALSE`, `flagged_as_junk = TRUE` in `bronze.bronze_events_channels` and recorded with
  `is_junk = TRUE` and a plain reason in `bronze.bronze_youtube_channel_classification`.
- When a LocalView channel's own title explicitly names a different place than LocalView's `st_fips` tag (for example
  `City of Santa Clara` vs `Santa Clarita`, or `Ypsilanti Township` vs `Ypsilanti` city), the loader matches on the
  channel's stated name instead of trusting the stale `st_fips`.
- Inserts use `ON CONFLICT (channel_id) DO NOTHING`, so existing catalog rows and classifications are never overwritten.

Tests: `packages/scrapers/tests/test_catalog_discovered_channels_4738.py`.

## Reviewed LocalView mis-tags and civic-uploader exception (#4810)

- **LocalView channel-level overrides in `int_recorded_meeting.sql`:** LocalView videos absent from
  `bronze.bronze_event_youtube` still check `int_localview_youtube_video_channels` against
  `youtube_channel_attribution_override` (with per-video rows winning over channel-wide rows). This routes
  `UCu73ZXEpzlx-clzs0Cg-6UQ` (`Ypsilanti Township`, `st_fips = 2689160`) to `ypsilanti_charter_2616189160` without
  moving the separate `City of Ypsilanti` (`st_fips = 2689140`, `UCdt2va7KtXTckQ_eWPrC1-Q`) meetings.
- **Empty bronze channel ids (#4810):** `int_youtube__attribution_override` also reads
  `int_localview_youtube_video_channels` when `bronze.bronze_event_youtube.channel_id` is empty, so
  `place_transcribed_meeting` does not keep the YouTube catalog's old city for those copies.
- **`Santa Clarita` -> `Santa Clara`:** `source_place_correction.csv` routes `('localview', 'CA', 'Santa Clarita')` to
  `santa_clara_0669084`; all 670 rows on that key come from `City of Santa Clara` (`UCBMGaWSyRhcGxg0fSG4msDA`).
- **`Next Door Radio` (`UC35Csc9ZhLHv0VC7hRuOrYw`) kept as a civic uploader:** the channel is flagged
  `is_government = FALSE, flagged_as_junk = TRUE` in `bronze.bronze_events_channels` because it is a music radio station,
  not a government-owned channel. Its existing `bronze.bronze_youtube_channel_classification` row
  (`is_government = TRUE, is_junk = FALSE, flag_reason = 'civic_fraction=1.00 (>= 0.3)'`) is intentionally kept because
  all 54 of its LocalView videos (and its stored `bronze.bronze_event_youtube` video) are City of Oxford, NC Board
  Meetings, where `oxford_3749800` otherwise holds only 6 recorded meetings.

Test: `dbt_project/tests/assert_recorded_meeting_santa_clara_ypsilanti_4810.sql`.

## A channel that films many governments (#5070)

New Brunswick Today (`UCK2FalZUk86UEXRWt-lFRDQ`) films meetings of about 30 New Jersey towns and counties. Until 2026-12-21
one channel-wide line filed all of them under New Brunswick: 2,642 recorded meetings, 2,137 with a title that doesn't name it.
Its channel-wide line in `youtube_channel_attribution_override` now has an empty `jurisdiction_id`, and each meeting whose
title starts with one government's name and one of its boards has its own line. School boards, state bodies, news clips and
names shared by several New Jersey governments (Franklin, Monroe) get no place. New videos on the channel get none either, until
a line is added.

## Three regional channels filed under one tiny town each (#4678)

Three channels film several governments, and every meeting without its own reviewed line fell to one small town:

| Channel | Films | Was filed under |
|---|---|---|
| Somervell County Salon | Glen Rose, its school district and Somervell County, Texas | Rose City, Texas |
| thesacnews | Sac County, Sac City and nearby towns, Iowa | Lake City, Texas |
| Lynn L. Martin | Alva, Woods and Alfalfa counties and area school boards, Oklahoma | Freedom, Oklahoma |

Each video has its own line, chosen from its title. A title that isn't clearly a meeting of one city, county or school
board we list (a hospital district, a chamber of commerce, a prison advisory board) gets a line with an empty
`jurisdiction_id`, so it counts for its state and no place.

There is no channel-wide line, unlike #5070: other videos on these channels already have the right place from our
catalog, and an empty channel-wide line would take it away. So a new video from one of these channels needs a look.
`assert_recorded_meeting_small_town_4678` fails when a reviewed line isn't followed.

## Large cities filed under a same-named place (#526)

On 2026-12-21 a review of the cities of 100,000+ people found three city channels filed under another place with the same
name: Lewisville TX under Lewisville AR, Murfreesboro TN under Murfreesboro AR, and Dearborn MI under Dearborn County IN.
Each has a channel-wide line in `youtube_channel_attribution_override`, with the channel's own words as evidence.
