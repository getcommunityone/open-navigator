{{ config(materialized='table') }}

/*
    The date in the title of an Open Publica meeting's own recording (#5709).

    GRAIN: one row per Open Publica meeting_id whose recording is a YouTube video with one clear date in its title.
    PK : meeting_id.

    The government writes that title ("Tuscaloosa City Council Meeting - Oct 27, 2026"), so it is better evidence than
    Open Publica's date, which is often the posting day. Checked on 30 December 2026 against the date said at the opening
    of 594 of these meetings: 530 say the title's date. In 57 the words give a third, earlier date, which is the last
    meeting's, read out when its minutes are approved. In 7 they give Open Publica's date, so the title is mistyped;
    meeting_openpublica keeps Open Publica's date there.

    THE VIDEO: the id in Open Publica's source_url, else the archive.org file name when it is a YouTube id (the rule of
    openpublica_youtube_mirror, which reads meeting_openpublica and so can't be used here).
    THE TITLE: YouTube's (stg_youtube__event), or the archive.org copy's (stg_bronze_internet_archive_item).
    LEFT OUT, so Open Publica's date stays under its other rules:
      * a title Open Publica wrote (the same words as its own title): it repeats their date;
      * two different dates in the title or titles;
      * a date after today;
      * a date a whole year away from Open Publica's, give or take a week: a year typed wrong ("January 6, 2026" as 2025).
*/

{%- set written_date = "(?<![a-z])(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\\.?\\s+[0-3]?[0-9](?:st|nd|rd|th)?,?\\s+20[0-9]{2}(?![0-9])"
    ~ "|(?<![0-9])20[0-9]{2}-[01][0-9]-[0-3][0-9](?![0-9])"
    ~ "|(?<![0-9.])[01]?[0-9][./-][0-3]?[0-9][./-](?:20)?[0-9]{2}(?![0-9])" %}

with source as (
    select
        meeting_id,
        lower(btrim(title)) as openpublica_title,
        meeting_date        as openpublica_date,
        video_id,
        case when video_url ~* '^https?://(www\.)?archive\.org/(download|details)/'
             then substring(video_url from '(?i)/([A-Za-z0-9_-]{11})\.(?:mp4|webm|mkv|mov|mp3|m4a|ogg|ogv|opus)(?:[?#].*)?$')
        end                 as file_name_id
    from {{ ref('stg_openpublica__meetings') }}
),

meeting as (
    select
        meeting_id, openpublica_title, openpublica_date,
        case when video_id ~ '^[A-Za-z0-9_-]{11}$' then video_id
             when file_name_id ~ '[A-Z_-]' then file_name_id end as video_id
    from source
),

title as (
    select video_id, title from {{ ref('stg_youtube__event') }}
    where title is not null and video_id in (select video_id from meeting where video_id is not null)
    union
    select youtube_video_id, title from {{ ref('stg_bronze_internet_archive_item') }}
    where title is not null and creator is distinct from 'OpenPublica'
      and youtube_video_id in (select video_id from meeting where video_id is not null)
),

written as (
    select m.meeting_id, m.video_id, m.openpublica_date, {{ date_in_title('w.found[1]') }} as title_date
    from meeting as m
    join title as t on t.video_id = m.video_id and lower(btrim(t.title)) is distinct from m.openpublica_title
    cross join lateral regexp_matches(t.title, '{{ written_date }}', 'gi') as w (found)
),

one_date as (
    select meeting_id, min(video_id) as video_id, min(title_date) as title_date,
           abs(min(title_date) - min(openpublica_date)) as days_apart
    from written
    where title_date is not null
    group by meeting_id
    having count(distinct title_date) = 1
)

select meeting_id::text as meeting_id, video_id::text as video_id, title_date::date as title_date
from one_date
where title_date <= current_date
  and not coalesce(days_apart > 300 and abs(days_apart - 365.25 * round(days_apart / 365.25)) <= 7, false)
