{{ config(materialized='table', tags=['marts', 'conversion', 'serving']) }}

/*
    Daily counts of the Write, Call, Attend and Ask-a-city action steps (#2297, step 6).
    Grain: one row per event_date x action x step x surface x topic_slug x state_code x jurisdiction_id.
    Counts only: the source rows carry no identity (bronze_conversion_event). A step with no rows has no
    row here, so a chart shows it as unavailable, never as zero (CLAUDE.md, No Fabricated Data).
    jurisdiction_id is kept only when it matches a row of jurisdictions (the foreign key); otherwise null.
    state is the full name, taken from the state's own jurisdictions row.
*/

with events as (
    select
        e.event_date,
        e.action,
        e.step,
        e.surface,
        e.topic_slug,
        e.state_code,
        j.jurisdiction_id
    from {{ source('bronze', 'bronze_conversion_event') }} e
    left join {{ ref('jurisdictions') }} j
        on j.jurisdiction_id = e.jurisdiction_id
),

state_names as (
    select state_code, max(state_name) as state
    from {{ ref('jurisdictions') }}
    where state_code is not null and state_name is not null
    group by state_code
),

counted as (
    select
        event_date, action, step, surface, topic_slug, state_code, jurisdiction_id,
        count(*)::integer as event_count
    from events
    group by 1, 2, 3, 4, 5, 6, 7
)

select
    md5(concat_ws('|',
        c.event_date::text, c.action, c.step, c.surface,
        coalesce(c.topic_slug, ''), coalesce(c.state_code, ''), coalesce(c.jurisdiction_id, ''))
    ) as conversion_event_daily_id,
    c.event_date,
    c.action,
    c.step,
    c.surface,
    c.topic_slug,
    c.state_code,
    s.state,
    c.jurisdiction_id,
    c.event_count
from counted c
left join state_names s on s.state_code = c.state_code
