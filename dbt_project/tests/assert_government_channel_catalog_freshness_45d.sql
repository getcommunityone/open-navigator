-- #562: government YouTube channels should not go 45+ days without a catalog
-- video when they are marked government in events_channels_search.
-- Warn-only for now: many channels are still catching up after discovery gaps;
-- severity can be raised to error once national crawls are current.
{{ config(severity='warn') }}

with channel_state as (
    -- gold.events_channels_search has no state_code (#4909); take it from bronze, as #4855 and #4858 do.
    select
        y.channel_id,
        max(y.state_code) as state_code
    from {{ source('bronze', 'bronze_event_youtube') }} as y
    where y.channel_id is not null
    group by 1
)

select
    ecs.channel_id,
    ecs.channel_title,
    cs.state_code,
    ecs.days_since_last_video,
    ecs.latest_video_date
from {{ ref('events_channels_search') }} as ecs
left join channel_state as cs
    on cs.channel_id = ecs.channel_id
where coalesce(ecs.is_government, false)
  and ecs.days_since_last_video is not null
  and ecs.days_since_last_video > 45
