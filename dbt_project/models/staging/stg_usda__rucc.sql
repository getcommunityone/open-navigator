{{ config(materialized='view') }}

/*
    Staging: USDA ERS Rural-Urban Continuum Codes 2023 (#1260). One row per county FIPS.

    rucc_2023 is an integer 1 to 9 (null when the source gives none). rural_urban follows the ERS metro / nonmetro
    split: codes 1 to 3 are metro ('urban'), 4 to 9 nonmetro ('rural') (decision, cloud worker 2, 2026-12-16, #1260).
*/

select
    county_fips::text                                  as county_fips,
    upper(nullif(trim(state), ''))::text               as state_code,
    nullif(trim(county_name), '')::text                as county_name,
    population_2020::integer                           as population_2020,
    rucc_2023::integer                                 as rucc_2023,
    (case
        when rucc_2023 between 1 and 3 then 'urban'
        when rucc_2023 between 4 and 9 then 'rural'
    end)::text                                         as rural_urban,
    nullif(trim(description), '')::text                as rucc_description,
    source_url::text                                   as source_url
from {{ source('bronze', 'bronze_usda_rucc') }}
where county_fips ~ '^[0-9]{5}$'
