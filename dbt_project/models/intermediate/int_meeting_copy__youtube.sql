{{
    config(
        materialized='table',
        tags=['intermediate', 'transcripts', 'meeting_key'],
        indexes=[
            {'columns': ['video_id'], 'unique': True},
            {'columns': ['main_id']}
        ]
    )
}}

/*
    YouTube videos that are the same meeting as another YouTube video, and that video (#3272).

    GRAIN: one row per video_id that is not its meeting's main video. PK: video_id. main_id never has a row of its own.

    THE RULES, on the candidates of int_meeting_copy__youtube_group (same government, date and title):
      1. same_title_overlap: at least 40% of the passages of the shorter transcript are in the longer one, word for
         word (int_meeting_copy__youtube_pair). The video with the longest transcript is the main one.
      2. same_meeting_part: the titles give different part numbers ("Part 1", "Part 2"). The lowest part is the main
         one. A video with no number counts as the first part only when no video is numbered 1 and it is the only one
         without a number. If two videos left after rule 1 have the same number, the group is left alone: it may be two
         meetings.
    The date and the title alone never merge two videos: read by hand on 2026-12-23, those whose words differ are often
    different boards, or one of them has the wrong date.
*/

{%- set min_score = 0.40 %}

with candidate as (
    select video_id, jurisdiction_id, meeting_date, base_title, part_no
    from {{ ref('int_meeting_copy__youtube_group') }}
),

-- A pair scored on an earlier night counts only while both videos are still in one group.
same_words as (
    select p.short_id, p.long_id, p.long_chars, p.score
    from {{ ref('int_meeting_copy__youtube_pair') }} as p
    join candidate as s on s.video_id = p.short_id
    join candidate as l
        on l.video_id = p.long_id
       and l.jurisdiction_id = s.jurisdiction_id
       and l.meeting_date = s.meeting_date
       and l.base_title = s.base_title
    where p.score >= {{ min_score }}
),

-- The longest video a copy matches that is not itself a copy.
copy as (
    select distinct on (w.short_id) w.short_id as video_id, w.long_id as main_id, w.score
    from same_words as w
    where not exists (select 1 from same_words as x where x.short_id = w.long_id)
    order by w.short_id, w.long_chars desc, w.long_id
),

remaining as (
    select
        c.*,
        count(*) filter (where c.part_no = 1) over g as first_parts,
        count(*) filter (where c.part_no is null) over g as unnumbered
    from candidate as c
    where not exists (select 1 from copy as k where k.video_id = c.video_id)
    window g as (partition by c.jurisdiction_id, c.meeting_date, c.base_title)
),

numbered as (
    select
        r.video_id, r.jurisdiction_id, r.meeting_date, r.base_title,
        coalesce(r.part_no, 0) as part_no
    from remaining as r
    where r.part_no is not null or (r.first_parts = 0 and r.unnumbered = 1)
),

part_group as (
    select
        jurisdiction_id, meeting_date, base_title,
        (array_agg(video_id order by part_no))[1] as main_id
    from numbered
    group by jurisdiction_id, meeting_date, base_title
    having count(*) > 1 and count(*) = count(distinct part_no)
),

part as (
    select n.video_id, g.main_id
    from numbered as n
    join part_group as g using (jurisdiction_id, meeting_date, base_title)
    where n.video_id <> g.main_id
)

select
    k.video_id::text                        as video_id,
    coalesce(p.main_id, k.main_id)::text    as main_id,
    'same_title_overlap'::text              as match_rule,
    k.score::numeric                        as match_score
from copy as k
left join part as p on p.video_id = k.main_id

union all

select p.video_id::text, p.main_id::text, 'same_meeting_part'::text, null::numeric
from part as p
