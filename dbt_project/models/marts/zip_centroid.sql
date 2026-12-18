{#- Both bronze tables can be absent on a fresh warehouse: the ZCTA gazetteer is loaded by
    ``python -m ingestion.census.gazetteer --types zcta`` and the HUD crosswalk by its own loader. Until each exists the
    model reads an empty, typed stand-in, so a build never fails. -#}
{#- Looked up by name, not through source(): inside a dbt unit test source() names the fixture, not the table. -#}
{%- set zcta_rel = adapter.get_relation(database=target.database, schema='bronze', identifier='bronze_jurisdictions_zcta') if execute else none -%}
{%- set hud_rel = adapter.get_relation(database=target.database, schema='bronze', identifier='bronze_jurisdictions_zip_county') if execute else none -%}

/*
    public.zip_centroid — the point to search around for a ZIP code (#2375): the Census ZCTA gazetteer's internal point.

    GRAIN: one row per ZIP Code Tabulation Area (ZCTA). A ZCTA approximates a USPS ZIP; a PO-box-only ZIP has none, and
    /api/health-centers/nearby says so rather than guessing a point. Census ZCTA gazetteer: public domain.

    state_code / state: the state of the ZIP's largest residential share in the HUD USPS ZIP-county crosswalk
    (usps_zip_pref_state, by res_ratio then tot_ratio). Null when HUD has no row for the ZIP: the gazetteer itself has
    no state.

    PK : zip
*/

with

zcta as (
{%- if zcta_rel is not none or not execute %}
    select geoid, intptlat, intptlong
    from {{ source('bronze', 'bronze_jurisdictions_zcta') }}
{%- else %}
    select null::text as geoid, null::numeric as intptlat, null::numeric as intptlong where false
{%- endif %}
),

hud as (
{%- if hud_rel is not none or not execute %}
    select zip, usps_zip_pref_state, res_ratio, tot_ratio
    from {{ source('bronze', 'bronze_jurisdictions_zip_county') }}
{%- else %}
    select null::text as zip, null::text as usps_zip_pref_state, null::numeric as res_ratio, null::numeric as tot_ratio
    where false
{%- endif %}
),

zip_state as (
    select distinct on (lpad(btrim(zip::text), 5, '0'))
        lpad(btrim(zip::text), 5, '0')                       as zip,
        upper(btrim(usps_zip_pref_state::text))              as state_code
    from hud
    where btrim(zip::text) ~ '^[0-9]{3,5}$'
      and upper(btrim(usps_zip_pref_state::text)) ~ '^[A-Z]{2}$'
    order by lpad(btrim(zip::text), 5, '0'),
             res_ratio::numeric desc nulls last,
             tot_ratio::numeric desc nulls last,
             upper(btrim(usps_zip_pref_state::text))
),

points as (
    select
        lpad(btrim(geoid::text), 5, '0')                     as zip,
        intptlat::double precision                           as latitude,
        intptlong::double precision                          as longitude
    from zcta
    where btrim(geoid::text) ~ '^[0-9]{3,5}$'
      and intptlat::double precision between -90 and 90
      and intptlong::double precision between -180 and 180
)

select distinct on (p.zip)
    p.zip::text                                              as zip,
    p.latitude::double precision                             as latitude,
    p.longitude::double precision                            as longitude,
    s.state_code::text                                       as state_code,
    {{ state_code_to_name('s.state_code') }}::text           as state
from points p
left join zip_state s on s.zip = p.zip
order by p.zip
