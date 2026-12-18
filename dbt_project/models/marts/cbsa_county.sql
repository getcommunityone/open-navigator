/*
    gold.cbsa_county — the metropolitan or micropolitan area (CBSA) each county belongs to (#4468), for a fair percent
    complete by metro area in the coverage report.

    GRAIN: one row per county in a CBSA, newest OMB delineation (July 2023: 1,915 counties in 393 metropolitan and 542
           micropolitan areas). Counties outside every CBSA have no row.
    PK   : county_jurisdiction_id
    FK   : county_jurisdiction_id -> jurisdictions; principal_city_jurisdiction_id -> jurisdictions (nullable)

    principal_city_jurisdiction_id is the area's first principal city in the Census list, the first name in its title
    ("Tuscaloosa" for "Tuscaloosa, AL"), matched on its Census place code. Source: U.S. Census Bureau, delineation
    files Lists 1 and 2 (public domain), loaded by `python -m ingestion.census.load_cbsa_delineation`.
*/

with latest as (
    select max(delineation_year) as delineation_year
    from {{ source('bronze', 'bronze_census_cbsa_county') }}
),

county_row as (
    select c.*
    from {{ source('bronze', 'bronze_census_cbsa_county') }} as c
    join latest as l on l.delineation_year = c.delineation_year
),

first_city as (
    select distinct on (p.cbsa_code) p.cbsa_code, p.state_fips, p.place_fips
    from {{ source('bronze', 'bronze_census_cbsa_principal_city') }} as p
    join latest as l on l.delineation_year = p.delineation_year
    order by p.cbsa_code, p.list_order
),

county_jurisdiction as (
    select jurisdiction_id, fips_code, state_code, state_name
    from {{ ref('jurisdictions') }}
    where jurisdiction_type = 'county'
),

city_jurisdiction as (
    select jurisdiction_id, fips_code
    from {{ ref('jurisdictions') }}
    where jurisdiction_type = 'city'
)

select
    j.jurisdiction_id::text                       as county_jurisdiction_id,
    c.cbsa_code::text                             as cbsa_code,
    c.cbsa_title::text                            as cbsa_title,
    c.cbsa_area_type::text                        as cbsa_type,
    (c.central_outlying = 'central')::boolean     as is_central_county,
    pc.jurisdiction_id::text                      as principal_city_jurisdiction_id,
    j.state_code::text                            as state_code,
    coalesce(j.state_name, c.state_name)::text    as state,
    c.delineation_year::integer                   as delineation_year
from county_row as c
join county_jurisdiction as j on j.fips_code = c.state_fips || c.county_fips
left join first_city as f on f.cbsa_code = c.cbsa_code
left join city_jurisdiction as pc on pc.fips_code = f.state_fips || f.place_fips
