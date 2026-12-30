{{
    config(
        materialized='table',
        tags=['intermediate', 'transcripts', 'meeting_key'],
        indexes=[
            {'columns': ['video_id'], 'unique': True},
            {'columns': ['jurisdiction_id', 'meeting_date', 'base_title']}
        ]
    )
}}

/*
    YouTube videos and archive.org recordings (#5700) that may be one meeting (#3272): the same government, the same date and
    the same title once the part number, "re-upload" and the language are taken out.

    GRAIN: one row per video_id, only for videos with at least one other video in the group. PK: video_id.
    part_no is the number the title gives ("Part 2", "pt. 2", "Part II", "2 of 5"), null when it gives none. "Session 2"
    is not a part: a council can hold two sessions in one day.

    A group is a list of candidates, never a match. Two boards can use one title on one day, so
    int_meeting_copy__youtube decides, on the words spoken or on different part numbers.
*/

{%- set part_word = '\\m(?:part|pt\\.?) ?#?([0-9]{1,2}|iv|v|i{1,3}|one|two|three|four|five)\\M' -%}
{%- set part_of = '\\m([0-9]{1,2}) of [0-9]{1,2}\\M' -%}
{%- set noise = '\\(?(?:in )?(?:spanish|espa[nñ]ol|asl)\\)?|re-?upload(?:ed)?|corrected|audio fixed' %}

with titled as (
    select
        r.video_id,
        r.jurisdiction_id,
        r.meeting_date,
        lower(r.title) as title
    from {{ ref('int_recorded_meeting') }} as r
    where {{ is_copy_candidate('r.video_id') }}
      and r.jurisdiction_id is not null
      and r.meeting_date is not null
      and r.title is not null
),

split as (
    select
        video_id,
        jurisdiction_id,
        meeting_date,
        coalesce(substring(title from '{{ part_word }}'), substring(title from '{{ part_of }}')) as part_text,
        trim(regexp_replace(
            regexp_replace(title, '{{ part_word }}|{{ part_of }}|{{ noise }}', ' ', 'g'), '[^a-z0-9]+', ' ', 'g'
        )) as base_title
    from titled
),

counted as (
    select *, count(*) over (partition by jurisdiction_id, meeting_date, base_title) as videos
    from split
    where base_title <> ''
)

select
    video_id::text        as video_id,
    jurisdiction_id::text as jurisdiction_id,
    meeting_date::date    as meeting_date,
    base_title::text      as base_title,
    (case
        when part_text ~ '^[0-9]+$' then part_text::integer
        when part_text in ('i', 'one') then 1
        when part_text in ('ii', 'two') then 2
        when part_text in ('iii', 'three') then 3
        when part_text in ('iv', 'four') then 4
        when part_text in ('v', 'five') then 5
    end)::integer         as part_no
from counted
where videos > 1
