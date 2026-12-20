-- #4332: a government YouTube channel must not lose mid-catalog months.
-- The 45-day freshness test only looks at the newest video, so a hole in older
-- months (Tuscaloosa Jul–Oct 2026 emptied while Nov stayed) still passes it.
--
-- This test fails when a government channel has zero catalog videos in a calendar
-- month that sits between two months that still have videos. The current month is
-- left out (it may still be filling). Severity is warn until national crawls are
-- current enough that seasonal quiet months are rare for government channels.
{{ config(severity='warn') }}

with government_channels as (
    select channel_id
    from {{ ref('events_channels_search') }}
    where coalesce(is_government, false)
      and channel_id is not null
),

monthly as (
    select
        y.channel_id,
        date_trunc('month', coalesce(y.event_date, y.published_at)::timestamp)::date as month_start,
        count(*)::integer as video_count,
        -- gold.events_channels_search has no state_code (#4858); take it from bronze, as #4855 does.
        max(y.state_code) as state_code
    from {{ source('bronze', 'bronze_event_youtube') }} as y
    inner join government_channels as g on g.channel_id = y.channel_id
    where coalesce(y.event_date, y.published_at) is not null
    group by 1, 2
),

-- A hole month has zero catalog rows, so roll state_code up to the channel.
channel_state as (
    select
        channel_id,
        max(state_code) as state_code
    from monthly
    group by 1
),

bounds as (
    select
        channel_id,
        min(month_start) as first_month,
        max(month_start) as last_month
    from monthly
    group by 1
),

month_spine as (
    select
        b.channel_id,
        gs::date as month_start
    from bounds as b
    cross join lateral generate_series(
        b.first_month,
        least(b.last_month, (date_trunc('month', current_date) - interval '1 month')::date),
        interval '1 month'
    ) as gs
),

holes as (
    select
        s.channel_id,
        s.month_start,
        coalesce(m.video_count, 0) as video_count
    from month_spine as s
    left join monthly as m
        on m.channel_id = s.channel_id
       and m.month_start = s.month_start
    where coalesce(m.video_count, 0) = 0
      -- A hole is a zero month with catalog videos both before and after it.
      and exists (
          select 1
          from monthly as before
          where before.channel_id = s.channel_id
            and before.month_start < s.month_start
            and before.video_count > 0
      )
      and exists (
          select 1
          from monthly as after
          where after.channel_id = s.channel_id
            and after.month_start > s.month_start
            and after.video_count > 0
      )
)

select
    h.channel_id,
    ecs.channel_title,
    cs.state_code,
    to_char(h.month_start, 'YYYY-MM') as calendar_month,
    h.video_count
from holes as h
left join {{ ref('events_channels_search') }} as ecs
    on ecs.channel_id = h.channel_id
left join channel_state as cs
    on cs.channel_id = h.channel_id
order by h.channel_id, h.month_start
