{{ config(severity='error', tags=['data_centers', 'privacy']) }}

/*
#3011: two school board recordings were counted on the data center pages because neither is filed under a jurisdiction
named for a school ("MPS Board Meeting 3-12-2024" and "Board Meeting | 11-10-2026", both Montgomery County, AL).
They, and any recording int_school_board_recording marks, never appear in the served data center tables, nor (#3322)
in meeting_comment, trending_term_evidence or meeting_passage_speaker.

Output: one row per offending (table, video_id).
*/

with held as (
    select video_id from {{ ref('int_school_board_recording') }}
    union
    select unnest(array['EWOsvyEvvg4', 'c1gCPwSRjVM'])
)

select 'data_center_meeting_mention' as served_table, video_id from {{ ref('data_center_meeting_mention') }}
where video_id in (select video_id from held)
union all
select 'data_center_meeting_lean', video_id from {{ ref('data_center_meeting_lean') }}
where video_id in (select video_id from held)
union all
select 'data_center_meeting_position', video_id from {{ ref('data_center_meeting_position') }}
where video_id in (select video_id from held)
union all
select 'data_center_comment', video_id from {{ ref('data_center_comment') }}
where video_id in (select video_id from held)
union all
select 'data_center_openpublica_comment', 'openpublica:' || meeting_id from {{ ref('data_center_openpublica_comment') }}
where 'openpublica:' || meeting_id in (select video_id from held)
-- #3322: and the comments, trending evidence and passage speakers served site-wide.
union all
select 'meeting_comment', video_id from {{ ref('meeting_comment') }}
where video_id in (select video_id from held)
union all
select 'trending_term_evidence', video_id from {{ ref('trending_term_evidence') }}
where video_id in (select video_id from held)
union all
select 'meeting_passage_speaker', video_id from {{ ref('meeting_passage_speaker') }}
where video_id in (select video_id from held)
