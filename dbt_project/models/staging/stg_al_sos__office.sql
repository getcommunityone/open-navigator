{{ config(materialized='view') }}

/*
    Staging: Alabama county officeholders from the Secretary of State's city-county lookup
    (https://www.sos.alabama.gov/city-county-lookup), #2554.

    Source (landed by ingestion.al_sos.lookup): bronze.bronze_al_sos_office, one row per page x office x county x address.

    GRAIN: one row per (county, office_title, full_name). The lookup prints each office twice, on the office's own page and
    on the county's page, and an officeholder with two courthouses once per courthouse. The county page's row is kept.
    An office that names nobody (every Board of Registrars) is left out: this list is of people.

    phone is the office's number as the state prints it, extension included. The courthouse addresses stay in bronze.
    The lookup lists current officeholders, so is_current is true. No email is published and none is inferred.
*/

with offices as (
    select
        o.office_id,
        o.page,
        trim(o.office_title)                                          as office_title,
        regexp_replace(trim(o.name), '\s+,', ',', 'g')                as full_name,
        trim(o.county)                                                as county,
        nullif(trim(o.phone), '')                                     as phone,
        o.source_url,
        o.fetched_at
    from {{ source('bronze', 'bronze_al_sos_office') }} as o
    where nullif(trim(o.name), '') is not null
      and nullif(trim(o.office_title), '') is not null
      and nullif(trim(o.county), '') is not null
)

select distinct on (county, office_title, full_name)
    office_id,
    office_title,
    full_name,
    county,
    county || ' County'                                               as jurisdiction_name,
    phone,
    source_url,
    'AL'                                                              as state_code,
    {{ state_code_to_name("'AL'") }}                                  as state,
    'county'                                                          as office,
    true                                                              as is_current,
    fetched_at
from offices
order by county, office_title, full_name, (page = 'county') desc, office_id
