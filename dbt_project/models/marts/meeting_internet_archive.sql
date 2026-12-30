{{ config(materialized='table', tags=['marts', 'internet_archive'], indexes=[{'columns': ['jurisdiction_id', 'meeting_date']}]) }}

/*
    Mart: government meetings from archive.org's Community Media collection, each with its government and its day (#4889, #4740, #5700).

    GRAIN: one row per archive.org identifier. PK identifier. FK jurisdiction_id -> jurisdictions.

    THE GOVERNMENT, in this order (match_method):
      youtube_id     the item is a YouTube video we already place (meeting_video_jurisdiction), so the site shows one place for both;
      title, source_channel, own_channel, station_town   int_internet_archive__meeting_place (#5699);
      uploader_seed  the hand-made list of uploaders.
    An item none of them places is not here: a meeting under the wrong town is worse than a missing one.

    THE DAY: the title's date (date_in_title) when it has one, else the item's own date. The item's date is usually the day the
    video was uploaded or scheduled: of 109,736 placed items with a date in the title, 81% give a day 1 to 45 days before the
    item's. Not used: a date after today, or one a whole year away give or take a week, which is a year typed wrong.
    meeting_date_source says which.

    has_transcript: we hold the words of the item's caption file. No summary is ever made up: summary_status is 'none'.
*/

with

placed as (
    select
        m.identifier, m.source_url, m.title, m.creator, m.youtube_video_id, m.in_meeting_video_jurisdiction, m.fetched_at,
        m.meeting_date as item_date,
        {{ date_in_title('m.title') }} as title_date,
        case when m.match_method = 'youtube_id' then m.jurisdiction_id else coalesce(p.jurisdiction_id, m.jurisdiction_id) end as jurisdiction_id,
        case when m.match_method = 'youtube_id' then m.match_method else coalesce(p.match_method, m.match_method) end as match_method
    from {{ ref('int_internet_archive_meeting') }} as m
    left join {{ ref('int_internet_archive__meeting_place') }} as p on p.identifier = m.identifier
    where (p.identifier is not null or (m.jurisdiction_id is not null and m.is_government_meeting))
      -- A ceremony, a show or a community bulletin board is not a meeting, whoever recorded it.
      and coalesce(m.title, '') !~* '\m(festival|giveaway|graduation|celebration|symphony|exhibit|blood\s+drive|holiday\s+wrap|awards|dedication|turkey|unveils|announcement|recycling\s+works|water\s+works|healthy\s+aging|artist|quilt|bulletin)\M'
      -- Anyone can upload to archive.org (AGENTS.md, "Content safety").
      and (coalesce(m.title, '') || ' ' || coalesce(m.creator, '')) !~* '{{ unsafe_listing_pattern() }}'
),

dated as (
    select
        *,
        coalesce(
            title_date <= current_date
            and not coalesce(abs(title_date - item_date) > 300
                             and abs(abs(title_date - item_date) - 365.25 * round(abs(title_date - item_date) / 365.25)) <= 7, false),
            false
        ) as is_title_date
    from placed
)

select
    d.identifier::text                                                     as identifier,
    d.jurisdiction_id::text                                                as jurisdiction_id,
    d.source_url::text                                                     as source_url,
    ('https://archive.org/embed/' || d.identifier)::text                   as embed_url,
    d.title::text                                                          as title,
    (case when d.is_title_date then d.title_date else d.item_date end)::date as meeting_date,
    (case when d.is_title_date then 'title'
          when d.item_date is not null then 'item' end)::text              as meeting_date_source,
    d.creator::text                                                        as creator,
    d.youtube_video_id::text                                               as youtube_video_id,
    ('https://www.youtube.com/watch?v=' || d.youtube_video_id)::text       as youtube_url,
    d.match_method::text                                                   as match_method,
    d.in_meeting_video_jurisdiction::boolean                               as in_meeting_video_jurisdiction,
    coalesce(b.subjects, '{}')::text[]                                     as subjects,
    (t.identifier is not null)::boolean                                    as has_transcript,
    'none'::text                                                           as summary_status,
    d.fetched_at::timestamptz                                              as fetched_at
from dated as d
left join {{ source('bronze', 'bronze_internet_archive_item') }} as b on b.identifier = d.identifier
left join {{ ref('stg_internet_archive__transcript') }} as t on t.identifier = d.identifier
