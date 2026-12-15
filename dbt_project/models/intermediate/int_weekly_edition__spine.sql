{{
    config(
        materialized='table',
        tags=['intermediate', 'editions'],
        indexes=[
            {'columns': ['jurisdiction_id', 'week_start'], 'unique': True},
        ]
    )
}}

{%- set launch_week = var('weekly_edition_launch_week', '2026-12-07') -%}

/*
    int_weekly_edition__spine: every edition there should be, up to the last full week (#3511, #3518;
    weekly-edition-design.md "Places", "Quiet weeks" and "Models").

    GRAIN: one row per (jurisdiction_id, week_start). PK: both. week_start is a Monday.

    - edition_kind 'place': every city, town or township and school district with a recorded meeting
      (int_weekly_edition__source).
    - edition_kind 'county_rollup': every county with a recorded meeting of its own or of a place linked to it in
      place_county. A county has one edition a week, and it is the roll-up: its own lines and its places' lines
      (int_weekly_edition__member).
    States get no edition.

    WHICH WEEKS (#3518). Quiet editions start at the launch week, var weekly_edition_launch_week
    ({{ launch_week }}, the Monday of that week):
      - before the launch week, only the weeks with at least one recorded meeting (for a roll-up, a meeting of the
        county or of any of its places) get an edition: a quiet week of history is an empty page nobody was sent;
      - from the launch week (or the week of the first recorded meeting, if later) to the last full week, every
        week gets one, quiet or not.
    The last full week is weekly_edition_last_week() (the week that ended before today, or before var
    edition_as_of).

    weekly_edition appends the rows of this spine it doesn't hold yet; it never rewrites one. A meeting loaded late
    for a week before the launch week that had no edition adds that week's edition on the next run (with lines),
    rather than going to "Analysed since last week".
*/

with place as (
    select jurisdiction_id::text as jurisdiction_id, jurisdiction_type::text as jurisdiction_type,
           concat_ws(', ', coalesce(display_name, name), state_name)::text as display_name
    from {{ ref('jurisdictions') }}
    where jurisdiction_type in ('city', 'town', 'school_district', 'county')
),

launch as (
    select date_trunc('week', '{{ launch_week }}'::date)::date as week_start
),

-- Every week an edition has a recorded meeting in: the place's own, or for a roll-up any member's.
meeting_week as (
    select distinct m.edition_jurisdiction_id as jurisdiction_id, s.week_start
    from {{ ref('int_weekly_edition__member') }} as m
    inner join {{ ref('int_weekly_edition__source') }} as s
        on s.jurisdiction_id = m.member_jurisdiction_id and s.source_kind = 'meeting'
),

edition_start as (
    select jurisdiction_id, min(week_start) as first_week
    from meeting_week
    group by jurisdiction_id
),

edition_week as (
    -- Before the launch week: only weeks with a recorded meeting.
    select mw.jurisdiction_id, mw.week_start
    from meeting_week as mw
    cross join launch as l
    where mw.week_start < l.week_start
      and mw.week_start <= {{ weekly_edition_last_week() }}
    union all
    -- From the launch week: every week, quiet or not.
    select e.jurisdiction_id, w.week_start::date
    from edition_start as e
    cross join launch as l
    cross join lateral generate_series(
        greatest(e.first_week, l.week_start), {{ weekly_edition_last_week() }}, interval '7 days'
    ) as w(week_start)
)

select
    w.jurisdiction_id::text                                                         as jurisdiction_id,
    w.week_start::date                                                              as week_start,
    (case when p.jurisdiction_type = 'county' then 'county_rollup' else 'place' end)::text as edition_kind,
    p.display_name::text                                                            as display_name
from edition_week as w
inner join place as p on p.jurisdiction_id = w.jurisdiction_id
