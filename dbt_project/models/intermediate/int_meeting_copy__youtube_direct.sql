{{ config(materialized='ephemeral', tags=['intermediate', 'transcripts', 'meeting_key']) }}

/*
    Two YouTube videos that hold the same words of one meeting (#3010), so the comment and data center marts count one.

    GRAIN: one row per (video_id, other_id), each pair in both directions. PK: (video_id, other_id).
    is_shorter = this video has fewer sampled word runs than the other: the copy a mart leaves out, when it holds both.

    Parts of one meeting ("Part 1", "Part 2") share a meeting_key but not their words, so they are not here: what is said
    in each part counts. Read int_meeting_copy__youtube for which videos are one meeting. Ephemeral, because the nightly
    rebuild of the tables it reads would drop a view (#1884).
*/

with pair as (
    select p.short_id, p.long_id
    from {{ ref('int_meeting_copy__youtube_overlap') }} as p
    left join {{ ref('int_meeting_copy__youtube') }} as s on s.video_id = p.short_id
    left join {{ ref('int_meeting_copy__youtube') }} as l on l.video_id = p.long_id
    where p.score >= 0.40
      and coalesce(s.main_id, p.short_id) = coalesce(l.main_id, p.long_id)
)

select short_id::text as video_id, long_id::text as other_id, true  as is_shorter from pair
union all
select long_id::text,              short_id::text,            false               from pair
