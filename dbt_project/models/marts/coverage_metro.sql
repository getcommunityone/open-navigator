/*
    gold.coverage_metro — how complete our record is for each metropolitan and micropolitan area (#4468), for the
    coverage report's metro view: a fairer percent complete than a count of ~90,000 small, overlapping governments.

    GRAIN: one row per CBSA (newest delineation in cbsa_county). Today's state only; the daily history of the national
           figures is in coverage_daily (jurisdiction_kind 'metro').
    PK   : cbsa_code
    FK   : principal_city_jurisdiction_id -> jurisdictions

    population is the sum of the area's counties' jurisdictions.population (NULL when none is known, never 0).
    A meeting page is a row of jurisdiction_meeting_source; a video is a row of meeting_video_jurisdiction.
    population_covered: the people of the area's counties whose county has a meeting page.
*/

with county as (
    select
        c.cbsa_code,
        c.cbsa_title,
        c.cbsa_type,
        c.county_jurisdiction_id,
        c.is_central_county,
        c.principal_city_jurisdiction_id,
        j.population::bigint as population
    from {{ ref('cbsa_county') }} as c
    left join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = c.county_jurisdiction_id
),

meeting_page as (
    select distinct jurisdiction_id from {{ ref('jurisdiction_meeting_source') }}
),

video as (
    select distinct jurisdiction_id from {{ ref('meeting_video_jurisdiction') }}
),

county_flags as (
    select
        c.*,
        mp.jurisdiction_id is not null as county_meeting_page,
        v.jurisdiction_id is not null as county_video
    from county as c
    left join meeting_page as mp on mp.jurisdiction_id = c.county_jurisdiction_id
    left join video as v on v.jurisdiction_id = c.county_jurisdiction_id
)

select
    f.cbsa_code::text                                                           as cbsa_code,
    max(f.cbsa_title)::text                                                     as cbsa_title,
    max(f.cbsa_type)::text                                                      as cbsa_type,
    max(f.principal_city_jurisdiction_id)::text                                 as principal_city_jurisdiction_id,
    count(*)::integer                                                           as counties,
    sum(f.population)::bigint                                                   as population,
    bool_or(pmp.jurisdiction_id is not null)::boolean                           as principal_city_meeting_page,
    bool_or(pv.jurisdiction_id is not null)::boolean                            as principal_city_video,
    coalesce(bool_or(f.county_meeting_page) filter (where f.is_central_county), false)::boolean
                                                                                as central_county_meeting_page,
    coalesce(bool_or(f.county_video) filter (where f.is_central_county), false)::boolean
                                                                                as central_county_video,
    (case when sum(f.population) is null then null
          else coalesce(sum(f.population) filter (where f.county_meeting_page), 0) end)::bigint
                                                                                as population_covered
from county_flags as f
left join meeting_page as pmp on pmp.jurisdiction_id = f.principal_city_jurisdiction_id
left join video as pv on pv.jurisdiction_id = f.principal_city_jurisdiction_id
group by f.cbsa_code
