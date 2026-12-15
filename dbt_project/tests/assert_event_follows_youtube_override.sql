{{ config(tags=['data_quality', 'youtube', 'event']) }}

-- #3387: a LocalView event of a hand-reviewed video (seed youtube_channel_attribution_override) carries the reviewed
-- place. A row here is an event still on the place the review moved the video away from (before the fix: 6,216).
-- Fix: rebuild event, or run repair_youtube_channel_attribution, which patches it in place.

select
    e.event_id,
    e.datasource_id      as video_id,
    o.jurisdiction_id    as reviewed_jurisdiction_id,
    e.jurisdiction_id    as served_jurisdiction_id,
    e.jurisdiction_name  as served_jurisdiction_name,
    o.state_code         as reviewed_state_code,
    e.state_code         as served_state_code
from {{ ref('event') }} e
join {{ ref('int_youtube__attribution_override') }} o on o.video_id = e.datasource_id
where e.source = 'localview'
  and (e.jurisdiction_id is distinct from o.jurisdiction_id
    or e.jurisdiction_name is distinct from o.jurisdiction_name
    or e.state_code is distinct from o.state_code)
