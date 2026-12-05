/*
    Guard for #1305: non-meeting videos (virtual/plant/facility tours, media or
    press briefings, podcasts, or recordings screened as government_other /
    not_government) must not carry an active council/board outcome_group in
    public.topic_meeting_lean.
*/
select
    l.video_id,
    l.topic_id,
    ttl.event_title,
    l.outcome_group
from {{ ref('topic_meeting_lean') }} as l
inner join {{ ref('topic_transcript_link') }} as ttl
    on ttl.video_id = l.video_id
   and ttl.topic_id = l.topic_id
left join {{ ref('stg_jev__video_meeting_kind') }} as k
    on k.video_id = l.video_id
where l.outcome_group in ('advanced', 'blocked', 'tabled_or_deferred')
  and (
      (k.meeting_kind is not null and k.meeting_kind not in ('government_meeting', 'town_hall'))
      or (
          k.meeting_kind is null
          and coalesce(ttl.event_title, '') ~* '\m(virtual\s+tour|facility\s+tour|plant\s+tour|media\s+briefing|press\s+briefing|press\s+conference|state\s+of\s+the\s+(?:city|county|community|town)|ribbon\s+cutting|podcast)\M'
          and coalesce(ttl.event_title, '') !~* '\m(meeting|hearing|session|council|commission|board|committee)\M'
      )
  )
