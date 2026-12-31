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
    YouTube videos that are the same meeting as another YouTube video, and that video (#3272, #3010). An archive.org
    recording ('ia:<identifier>', #5700) is compared the same way: town TV stations put one recording on both.

    GRAIN: one row per video_id that is not its meeting's main video. PK: video_id. main_id never has a row of its own.

    THE RULES. 1 and 3 are for the candidates of int_meeting_copy__youtube_group (same government, date and title):
      1. same_title_overlap: at least 40% of the passages of the shorter transcript are in the longer one, word for
         word (int_meeting_copy__youtube_pair). The video with the longest transcript is the main one.
      2. same_words (#3010): two videos of one government, whatever their titles, share at least 50% of the shorter
         one's sampled word runs on the same date, or 90% when the dates are 1 to 3 days apart
         (int_meeting_copy__youtube_overlap). This is a meeting on two channels, or the clip of one agenda item. The
         video with the most words is the main one.
      3. same_meeting_part: the titles give different part numbers ("Part 1", "Part 2"). The lowest part is the main
         one, unless a part is also a copy of a video outside the group (the full recording): then that video is, for all
         the parts. A video with no number counts as the first part only when no video is numbered 1 and it is the only one
         without a number. If two videos left after rules 1 and 2 have the same number, the group is left alone: it may be two
         meetings.
    The date and the title alone never merge two videos: read by hand on 2026-12-23, those whose words differ are often
    different boards, or one of them has the wrong date. Days apart need 90% because a city channel can show the same
    filler before two meetings (Atlanta, 58%).
    Between a YouTube video and an archive.org recording the YouTube one is the main one, because its readings, clips and
    links are there already, unless the archive.org one is more than twice as long (a clip against the full meeting).
*/

{%- set min_score = 0.40 -%}
{%- set day_score = 0.50 -%}
{%- set day_shared = 15 -%}
{%- set near_score = 0.90 -%}
{%- set near_shared = 30 -%}
{%- set youtube_weight = 2 %}

with recursive candidate as (
    select video_id, jurisdiction_id, meeting_date, base_title, part_no
    from {{ ref('int_meeting_copy__youtube_group') }}
),

-- A pair scored on an earlier night counts only while both videos are still in one group.
title_pair as (
    select p.short_id, p.long_id, p.short_chars, p.long_chars, p.score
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
    where {{ is_copy_candidate('video_id') }}
),

-- #3010: any titles.
word_pair as (
    select p.short_id, p.long_id, p.short_runs, p.long_runs, p.score
    from {{ ref('int_meeting_copy__youtube_overlap') }} as p
    join recorded as s on s.video_id = p.short_id
    join recorded as l on l.video_id = p.long_id and l.jurisdiction_id = s.jurisdiction_id
    where (l.meeting_date = s.meeting_date and p.score >= {{ day_score }} and p.shared_runs >= {{ day_shared }})
       or (abs(l.meeting_date - s.meeting_date) between 1 and 3
           and p.score >= {{ near_score }} and p.shared_runs >= {{ near_shared }})
),

-- The two measures can disagree on which of two near-equal videos is longer, and three such videos then each look like
-- a copy of the next. So every video gets one length, in characters: about 88 for each sampled run.
size as (
    select video_id, coalesce(max(runs) * 88, max(chars)) * (case when video_id like 'ia:%' then 1 else {{ youtube_weight }} end) as size
    from (
        select short_id as video_id, short_runs as runs, null::bigint as chars from word_pair
        union all select long_id, long_runs, null from word_pair
        union all select short_id, null, short_chars from title_pair
        union all select long_id, null, long_chars from title_pair
    ) as v
    group by video_id
),

pair as (
    select short_id as a, long_id as b, score, 'same_title_overlap' as match_rule from title_pair
    union all
    select short_id, long_id, score, 'same_words' from word_pair
),

-- Each copy points at one longer video it matches: one with the same title first, then the longest.
copy as (
    select distinct on (p.video_id) p.video_id, p.copy_of, p.match_rule, p.score
    from (
        select
            case when (x.size, x.video_id) < (y.size, y.video_id) then x.video_id else y.video_id end as video_id,
            case when (x.size, x.video_id) < (y.size, y.video_id) then y.video_id else x.video_id end as copy_of,
            greatest(x.size, y.size) as long_size,
            w.match_rule, w.score
        from pair as w
        join size as x on x.video_id = w.a
        join size as y on y.video_id = w.b
    ) as p
    order by p.video_id, (p.match_rule = 'same_title_overlap') desc, p.long_size desc, p.copy_of, p.score desc
),

-- A copy of a video in its own group is out. A copy of a video with another title still stands for its part here.
remaining as (
    select
        c.*,
        count(*) filter (where c.part_no = 1) over g as first_parts,
        count(*) filter (where c.part_no is null) over g as unnumbered
    from candidate as c
    left join copy as k on k.video_id = c.video_id
    where k.video_id is null or k.match_rule = 'same_words'
    window g as (partition by c.jurisdiction_id, c.meeting_date, c.base_title)
),

numbered as (
    select r.video_id, r.jurisdiction_id, r.meeting_date, r.base_title, coalesce(r.part_no, 0) as part_no
    from remaining as r
    where r.part_no is not null or (r.first_parts = 0 and r.unnumbered = 1)
),

part_group as (
    select jurisdiction_id, meeting_date, base_title, (array_agg(video_id order by part_no))[1] as first_part
    from numbered
    group by jurisdiction_id, meeting_date, base_title
    having count(*) > 1 and count(*) = count(distinct part_no)
),

part as (
    select n.video_id, n.part_no, g.first_part
    from numbered as n
    join part_group as g using (jurisdiction_id, meeting_date, base_title)
),

-- One meeting is every video these links join, so a part that is also a copy of the full recording brings its other
-- parts with it.
link as (
    select video_id, copy_of as other_id from copy
    union select copy_of, video_id from copy
    union select video_id, first_part from part
    union select first_part, video_id from part
),

joined as (
    select video_id, video_id as other_id from link
    union
    select j.video_id, l.other_id
    from joined as j
    join link as l on l.video_id = j.other_id
),

-- The main video is never a copy: the longest one that is not a part, else the lowest part.
main as (
    select distinct on (j.video_id) j.video_id, j.other_id as main_id
    from joined as j
    left join part as p on p.video_id = j.other_id
    left join size as z on z.video_id = j.other_id
    where not exists (select 1 from copy as k where k.video_id = j.other_id)
    order by j.video_id, (p.video_id is null) desc, p.part_no, z.size desc nulls last, j.other_id
)

select
    m.video_id::text                                        as video_id,
    m.main_id::text                                         as main_id,
    coalesce(k.match_rule, 'same_meeting_part')::text       as match_rule,
    k.score::numeric                                        as match_score
from main as m
left join copy as k on k.video_id = m.video_id
where m.video_id <> m.main_id
