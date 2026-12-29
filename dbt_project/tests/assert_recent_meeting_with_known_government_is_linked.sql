/*
#5470 — a meeting dated in the last 90 days, whose named government is in jurisdictions, must have its row in
event_meeting_jurisdiction. The government is the one civic_event holds for the recording, or else the only one in
the state with the meeting's name and kind. A meeting whose body belongs to another government is not expected to
be linked, and neither is a name that fits several governments. Returns the meetings left unlinked.
*/
with recent as (
    select *
    from {{ ref('event_meeting') }}
    where {{ safe_iso_date('meeting_date') }} between current_date - 90 and current_date
      and nullif(btrim(jurisdiction_name), '') is not null
      and not exists (
          select 1 from {{ ref('event_meeting_jurisdiction') }} as linked
          where linked.event_meeting_id = {{ ref('event_meeting') }}.event_meeting_id
      )
),

named as (
    select
        m.event_meeting_id,
        coalesce(
            max(j.jurisdiction_id) filter (where j.jurisdiction_id = e.jurisdiction_id),
            case when count(*) = 1 then max(j.jurisdiction_id) end
        ) as jurisdiction_id
    from recent as m
    inner join {{ ref('jurisdictions') }} as j
        on {{ civic_event_government_agrees('m', 'j') }}
    left join {{ source('civic_core', 'civic_event') }} as e
        on e.id = m.c1_event_id
    group by m.event_meeting_id
)

select m.event_meeting_id, m.video_id, m.state_code, m.jurisdiction_name, m.body_name, n.jurisdiction_id
from named as n
inner join recent as m on m.event_meeting_id = n.event_meeting_id
inner join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = n.jurisdiction_id
where not {{ civic_event_body_conflicts('m', 'j') }}
