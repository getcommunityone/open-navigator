{{ config(materialized='table', tags=['intermediate', 'internet_archive']) }}

/*
    Intermediate: archive.org Community Media items matched to jurisdictions and existing videos (#4885, #4740).

    Grain: one row per archive.org identifier (PK).
    Match order:
      1. youtube_id: exact match on youtube_video_id -> public.meeting_video_jurisdiction.video_id
      2. uploader_seed: exact match on creator -> seeds/internet_archive_uploader_jurisdiction.csv
      3. unmatched: jurisdiction_id is NULL

    is_government_meeting screens titles naming a public body or formal hearing/briefing/town hall so non-meeting
    videos from government channels (e.g. festivals, train unveilings, turkey giveaways, awards) are excluded from
    meeting views while remaining auditable here.
*/

with

items as (
    select * from {{ ref('stg_bronze_internet_archive_item') }}
),

mvj as (
    select
        video_id,
        min(jurisdiction_id) as jurisdiction_id
    from {{ ref('meeting_video_jurisdiction') }}
    where video_id is not null
      and jurisdiction_id is not null
    group by video_id
),

uploader_seed as (
    select
        btrim(creator) as creator,
        btrim(jurisdiction_id) as jurisdiction_id
    from {{ ref('internet_archive_uploader_jurisdiction') }}
),

matched as (
    select
        i.identifier,
        i.archive_url as source_url,
        i.title,
        i.meeting_date,
        i.meeting_year,
        i.creator,
        i.youtube_video_id,
        coalesce(mvj.jurisdiction_id, us.jurisdiction_id) as jurisdiction_id,
        case
            when mvj.jurisdiction_id is not null then 'youtube_id'
            when us.jurisdiction_id is not null then 'uploader_seed'
            else 'unmatched'
        end::text as match_method,
        (mvj.video_id is not null) as in_meeting_video_jurisdiction,
        (
            coalesce(i.title, '') ~* '\m(council|committee|committeet|commission|board|authority|hearing|briefing|town\s+hall|subcommittee|task\s+force|selectboard|aldermen|trustees|community\s+development\s+meeting)\M'
            and coalesce(i.title, '') !~* '\m(festival|giveaway|graduation|celebration|symphony|exhibit|blood\s+drive|holiday\s+wrap|awards|dedication|turkey|unveils|announcement|recycling\s+works|water\s+works|healthy\s+aging|artist|quilt)\M'
        ) as is_government_meeting,
        i.mp3_file,
        i.mp3_bytes,
        i.formats,
        i.fetched_at
    from items as i
    left join mvj
        on i.youtube_video_id is not null
       and mvj.video_id = i.youtube_video_id
    left join uploader_seed as us
        on i.creator is not null
       and us.creator = i.creator
)

select * from matched
