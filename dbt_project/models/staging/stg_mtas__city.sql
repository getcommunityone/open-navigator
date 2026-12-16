{#- The bronze table is created by the first ``python -m ingestion.mtas.cities`` load. Until it exists this model reads
    an empty, typed stand-in, so a build never fails on a warehouse that hasn't loaded the directory. -#}
{%- set mtas_rel = load_relation(source('bronze', 'bronze_mtas_city')) if execute else none -%}
{{ config(materialized='view') }}

/*
    Staging (#2748): the University of Tennessee MTAS city directory, typed.

    GRAIN: one row per city as MTAS publishes it (the bronze PK). MTAS notes it does not verify what municipalities
    send, so the address and office hours are carried as listed. name_key is the place-name match key
    (normalize_jurisdiction_label_for_match), county_key the same for the county.
*/

with src as (
{%- if mtas_rel is not none or not execute %}
    select city, address, zip, office_hours, population, county, grand_division, source_url, fetched_at
    from {{ source('bronze', 'bronze_mtas_city') }}
{%- else %}
    select
        null::text as city, null::text as address, null::text as zip, null::text as office_hours,
        null::integer as population, null::text as county, null::text as grand_division, null::text as source_url,
        null::timestamptz as fetched_at
    where false
{%- endif %}
)

select
    btrim(city)::text                                                       as city,
    nullif(btrim(address), '')::text                                        as address,
    nullif(btrim(zip), '')::text                                            as zip,
    nullif(btrim(office_hours), '')::text                                   as office_hours,
    population::integer                                                     as population,
    nullif(btrim(county), '')::text                                         as county,
    nullif(btrim(grand_division), '')::text                                 as grand_division,
    nullif(btrim(source_url), '')::text                                     as source_url,
    fetched_at::timestamptz                                                 as fetched_at,
    'TN'::text                                                              as state_code,
    {{ state_code_to_name("'TN'") }}::text                                  as state,
    {{ normalize_jurisdiction_label_for_match('city') }}::text              as name_key,
    {{ normalize_jurisdiction_label_for_match('county') }}::text            as county_key
from src
where nullif(btrim(city), '') is not null
