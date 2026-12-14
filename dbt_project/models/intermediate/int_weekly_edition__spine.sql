{{
    config(
        materialized='table',
        tags=['intermediate', 'editions'],
        indexes=[
            {'columns': ['jurisdiction_id', 'week_start'], 'unique': True},
        ]
    )
}}

/*
    int_weekly_edition__spine: every edition there should be, up to the last full week (#3511,
    weekly-edition-design.md "Places" and "Models").

    GRAIN: one row per (jurisdiction_id, week_start). PK: both. week_start is a Monday.

    - edition_kind 'place': every city, town or township and school district with a recorded meeting
      (int_weekly_edition__source), from the week of its first recorded meeting to the last full week, every week,
      quiet or not.
    - edition_kind 'county_rollup': every county with a recorded meeting of its own or of a place linked to it in
      place_county, from the first such week. A county has one edition a week, and it is the roll-up: its own
      lines and its places' lines (int_weekly_edition__member).
    States get no edition. The last full week is weekly_edition_last_week() (the week that ended before today, or
    before var edition_as_of).

    weekly_edition appends the rows of this spine it doesn't hold yet; it never rewrites one.
*/

with place as (
    select jurisdiction_id::text as jurisdiction_id, jurisdiction_type::text as jurisdiction_type,
           concat_ws(', ', coalesce(display_name, name), state_name)::text as display_name
    from {{ ref('jurisdictions') }}
    where jurisdiction_type in ('city', 'town', 'school_district', 'county')
),

first_meeting as (
    select s.jurisdiction_id, min(s.week_start) as first_week
    from {{ ref('int_weekly_edition__source') }} as s
    where s.source_kind = 'meeting'
    group by s.jurisdiction_id
),

member as (
    select edition_jurisdiction_id, member_jurisdiction_id
    from {{ ref('int_weekly_edition__member') }}
),

edition_start as (
    select m.edition_jurisdiction_id as jurisdiction_id, min(f.first_week) as first_week
    from member as m
    inner join first_meeting as f on f.jurisdiction_id = m.member_jurisdiction_id
    group by m.edition_jurisdiction_id
)

select
    e.jurisdiction_id::text                                                         as jurisdiction_id,
    w.week_start::date                                                              as week_start,
    (case when p.jurisdiction_type = 'county' then 'county_rollup' else 'place' end)::text as edition_kind,
    p.display_name::text                                                            as display_name
from edition_start as e
inner join place as p on p.jurisdiction_id = e.jurisdiction_id
cross join lateral generate_series(e.first_week, {{ weekly_edition_last_week() }}, interval '7 days') as w(week_start)
