{{ config(severity='error', tags=['data_centers']) }}

/*
#3009: recap, highlight, news conference, ceremony and news videos were counted as meetings on the data center pages.
The 14 Alabama recordings below (Auburn Mayor's Minutes recaps, Birmingham highlights / news conference / NLC /
New Voices, Cullman news programmes, Montgomery flag raising / State of Our Community / Mayor's Take, a Scottsboro
chamber segment), and every recording int_not_a_meeting_recording marks, never appear in the served tables.

Output: one row per offending (table, video_id).
*/

with held as (
    select video_id from {{ ref('int_not_a_meeting_recording') }}
    union
    select unnest(array[
        'u4CuGlAyTtM', 'ycF5CH4zR-I', 'UGUdFtDFhME',
        '6HnqOeeXVyY', 'pkyuXH89d1M', 'AVlQUgKK3Kw', 'hLoOl7pbrSM', 'NwtY4c3NbvU',
        'dQyHdxckKlc', '0vpLm-0NN04',
        'A-DCODljm1s', 'zTOTi0uXp34', '8DwHXudp2Po',
        'ae4kSskwO3s'
    ])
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
select 'meeting_comment', video_id from {{ ref('meeting_comment') }}
where video_id in (select video_id from held)
