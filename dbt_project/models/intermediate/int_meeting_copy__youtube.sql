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
    YouTube videos that are the same meeting as another YouTube video, and that video (#3272, #3010).

    GRAIN: one row per video_id that is not its meeting's main video. PK: video_id. main_id never has a row of its own.

    THE RULES. 1 and 3 are for the candidates of int_meeting_copy__youtube_group (same government, date and title):
      1. same_title_overlap: at least 40% of the passages of the shorter transcript are in the longer one, word for
         word (int_meeting_copy__youtube_pair). The video with the longest transcript is the main one.
      2. same_words (#3010): two videos of one government, whatever their titles, share at least 50% of the shorter
         one's sampled word runs on the same date, or 90% when the dates are 1 to 3 days apart
         (int_meeting_copy__youtube_overlap). This is a meeting on two channels, or the clip of one agenda item. The
         video with the most words is the main one.
      3. same_meeting_part: the titles give different part numbers ("Part 1", "Part 2"). The lowest part is the main
         one. A video with no number counts as the first part only when no video is numbered 1 and it is the only one
         without a number. If two videos left after rules 1 and 2 have the same number, the group is left alone: it may be two
         meetings.
    The date and the title alone never merge two videos: read by hand on 2026-12-23, those whose words differ are often
    different boards, or one of them has the wrong date. Days apart need 90% because a city channel can show the same
    filler before two meetings (Atlanta, 58%).
*/

{%- set min_score = 0.40 -%}
{%- set day_score = 0.50 -%}
{%- set day_shared = 15 -%}
{%- set near_score = 0.90 -%}
{%- set near_shared = 30 %}

with candidate as (
    select video_id, jurisdiction_id, meeting_date, base_title, part_no
    from {{ ref('int_meeting_copy__youtube_group') }}
),

-- A pair scored on an earlier night counts only while both videos are still in one group.
title_pair as (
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

recorded as (
    select video_id, jurisdiction_id, meeting_date
    from {{ ref('int_recorded_meeting') }}
    where video_id !~ ':'
),

-- #3010: any titles. A pair title_pair holds is left to it, so the two measures never disagree on which is longer.
word_pair as (
    select p.short_id, p.long_id, p.long_runs, p.score
    from {{ ref('int_meeting_copy__youtube_overlap') }} as p
    join recorded as s on s.video_id = p.short_id
    join recorded as l on l.video_id = p.long_id and l.jurisdiction_id = s.jurisdiction_id
    where (
            (l.meeting_date = s.meeting_date and p.score >= {{ day_score }} and p.shared_runs >= {{ day_shared }})
            or (abs(l.meeting_date - s.meeting_date) between 1 and 3
                and p.score >= {{ near_score }} and p.shared_runs >= {{ near_shared }})
        )
      and not exists (select 1 from title_pair as t where t.short_id = p.short_id and t.long_id = p.long_id)
      and not exists (select 1 from title_pair as t where t.short_id = p.long_id and t.long_id = p.short_id)
),

same_words as (
    select short_id, long_id, long_chars as long_size, score, 'same_title_overlap' as match_rule from title_pair
    union all
    select short_id, long_id, long_runs, score, 'same_words' from word_pair
),

-- The longest video a copy matches that is not itself a copy, one with the same title first.
copy as (
    select distinct on (w.short_id) w.short_id as video_id, w.long_id as main_id, w.match_rule, w.score
    from same_words as w
    where not exists (select 1 from same_words as x where x.short_id = w.long_id)
    order by w.short_id, (w.match_rule = 'same_title_overlap') desc, w.long_size desc, w.long_id
),

-- A copy of a video in its own group is out. A copy of a video with another title still stands for its part here.
remaining as (
    select
        c.*,
        k.main_id as copy_of,
        count(*) filter (where c.part_no = 1) over g as first_parts,
        count(*) filter (where c.part_no is null) over g as unnumbered
    from candidate as c
    left join copy as k on k.video_id = c.video_id
    where k.video_id is null or k.match_rule = 'same_words'
    window g as (partition by c.jurisdiction_id, c.meeting_date, c.base_title)
),

numbered as (
    select
        r.video_id, r.copy_of, r.jurisdiction_id, r.meeting_date, r.base_title,
        coalesce(r.part_no, 0) as part_no
    from remaining as r
    where r.part_no is not null or (r.first_parts = 0 and r.unnumbered = 1)
),

part_group as (
    select
        jurisdiction_id, meeting_date, base_title,
        (array_agg(coalesce(copy_of, video_id) order by part_no))[1] as main_id
    from numbered
    group by jurisdiction_id, meeting_date, base_title
    having count(*) > 1 and count(*) = count(distinct part_no)
),

part as (
    select n.video_id, g.main_id
    from numbered as n
    join part_group as g using (jurisdiction_id, meeting_date, base_title)
    where n.copy_of is null and n.video_id <> g.main_id
),

link as (
    select video_id, main_id, match_rule, score as match_score from copy
    union all
    select video_id, main_id, 'same_meeting_part', null::numeric from part
),

-- A re-upload of Part 2 points at Part 2, which points at Part 1: follow the links to the end.
followed as (
    select a.video_id, coalesce(c.main_id, b.main_id, a.main_id) as main_id, a.match_rule, a.match_score
    from link as a
    left join link as b on b.video_id = a.main_id
    left join link as c on c.video_id = b.main_id
)

select
    f.video_id::text        as video_id,
    f.main_id::text         as main_id,
    f.match_rule::text      as match_rule,
    f.match_score::numeric  as match_score
from followed as f
where not exists (select 1 from link as x where x.video_id = f.main_id)
