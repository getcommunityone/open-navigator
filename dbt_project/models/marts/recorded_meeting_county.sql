{{
    config(
        materialized='table',
        on_schema_change='fail',
        tags=['marts', 'serving', 'transcripts', 'timeline'],
        contract={'enforced': true},
        indexes=[
            {'columns': ['state_code']},
        ]
    )
}}

/*
    Recorded coverage per county (#1918), so the county map can tell a county we record meetings in from one we have no
    recordings from yet (the state maps do this from recorded_meeting_year, #1693).

    GRAIN: one row per county_geoid (5-digit FIPS) with at least one recorded meeting. PK county_geoid; FK
    county_jurisdiction_id -> jurisdictions (the county's own row). A county with no row has no recorded meeting.

    How a government is placed in a county:
      - a county government is its own county;
      - a city, town or school district is in the counties place_county links it to (#3511: towns by the county code in
        their geoid, cities by overlaying the Census place and county boundaries, school districts by their point). A
        city in two counties counts in both, because its meetings are recorded meetings in each, so the counties of a
        state can sum to more than the state's total; a county's own figure never counts a meeting twice.
      - a government with no county link (a state agency, a government with no geoid) is left out.
    Counts come from recorded_meeting_year (one row per government per year, one meeting per meeting_key, #3218), all
    years. No LLM; rebuilt on every dbt run.
*/

with recorded as (
    select jurisdiction_id::text as jurisdiction_id, sum(recorded_meetings)::int as meetings
    from {{ ref('recorded_meeting_year') }}
    where jurisdiction_id is not null
    group by jurisdiction_id
),

county as (
    -- one county row per geoid, so the PK holds even if jurisdictions ever carries a duplicate
    select distinct on (geoid)
           jurisdiction_id::text as county_jurisdiction_id,
           geoid::text           as county_geoid,
           name::text            as county,
           state_code::text      as state_code,
           state_name::text      as state
    from {{ ref('jurisdictions') }}
    where jurisdiction_type = 'county'
      and geoid is not null and length(geoid) = 5
    order by geoid, jurisdiction_id
),

government_county as (
    -- the county governments themselves
    select r.jurisdiction_id, c.county_jurisdiction_id, r.meetings
    from recorded as r
    inner join county as c on c.county_jurisdiction_id = r.jurisdiction_id
    union all
    -- cities, towns and school districts, by place_county
    select r.jurisdiction_id, pc.county_jurisdiction_id::text, r.meetings
    from recorded as r
    inner join {{ ref('place_county') }} as pc on pc.jurisdiction_id = r.jurisdiction_id
)

select
    c.county_geoid::text                                as county_geoid,
    c.county_jurisdiction_id::text                      as county_jurisdiction_id,
    c.county::text                                      as county,
    c.state_code::text                                  as state_code,
    c.state::text                                       as state,
    count(distinct g.jurisdiction_id)::int              as governments,
    sum(g.meetings)::int                                as meetings
from government_county as g
inner join county as c on c.county_jurisdiction_id = g.county_jurisdiction_id
group by c.county_geoid, c.county_jurisdiction_id, c.county, c.state_code, c.state
having sum(g.meetings) > 0
