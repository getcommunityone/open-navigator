-- #2228: local STR alliances in Dallas, San Diego and Virginia Beach count the topic 100003
-- transcript links for that city, including meetings with no meeting_video_jurisdiction row.
with expected as (
    select
        l.jurisdiction_name,
        l.state_code,
        count(distinct l.video_id)::integer as n_meetings
    from {{ ref('topic_transcript_link') }} as l
    where l.topic_id = 100003
      and (
          (l.state_code = 'TX' and l.jurisdiction_name = 'Dallas')
          or (l.state_code = 'CA' and l.jurisdiction_name = 'San Diego')
          or (l.state_code = 'VA' and l.jurisdiction_name = 'Virginia Beach')
      )
    group by l.jurisdiction_name, l.state_code
),

actual as (
    select
        j.name as jurisdiction_name,
        a.state_code,
        a.str_meeting_count
    from {{ ref('str_alliance') }} as a
    join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = a.jurisdiction_id
    where a.scope = 'local'
      and j.jurisdiction_type = 'city'
      and (
          (a.state_code = 'TX' and j.name = 'Dallas')
          or (a.state_code = 'CA' and j.name = 'San Diego')
          or (a.state_code = 'VA' and j.name = 'Virginia Beach')
      )
)

select
    e.jurisdiction_name,
    e.state_code,
    e.n_meetings as expected_meetings,
    a.str_meeting_count as actual_meetings
from expected as e
left join actual as a
  on a.jurisdiction_name = e.jurisdiction_name
 and a.state_code = e.state_code
where a.str_meeting_count is distinct from e.n_meetings
   or e.n_meetings = 0
