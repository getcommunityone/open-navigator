-- #519: event_decision must not serve two source_ai_model values for one video.
-- The grain is the meeting video, read from event_meeting (#2691: analysis_id is the meeting id,
-- not a bronze analysis id, so it must not be joined to bronze_events_analysis_ai).
select
    m.video_id,
    count(distinct ed.source_ai_model) as n_models
from {{ ref('event_decision') }} ed
inner join {{ ref('event_meeting') }} m
    on m.event_meeting_id = ed.analysis_id
where m.video_id is not null
group by m.video_id
having count(distinct ed.source_ai_model) > 1
