/*
    Staging: the post office name of each ZIP code (#5825).
    Grain: one row per 5-digit ZIP. Source: HUD USPS ZIP-county crosswalk (bronze_jurisdictions_zip_county), which gives the
    name the Postal Service prefers for the ZIP, in capitals ("BUHL", "MC CALLA"). A ZIP in two counties has the name once.
    name_key compares names however they are written: "SAINT LOUIS" and "St. Louis" are both "saintlouis".
*/
with named as (
    select distinct on (zip)
        zip::text                                                                           as zip,
        regexp_replace(initcap(btrim(usps_zip_pref_city)), '\mMc ([[:alpha:]])', 'Mc\1')::text as post_office_name,
        upper(btrim(usps_zip_pref_state))::text                                             as state_code
    from {{ source('bronze', 'bronze_jurisdictions_zip_county') }}
    where nullif(btrim(usps_zip_pref_city), '') is not null
      and nullif(btrim(usps_zip_pref_state), '') is not null
    order by zip, tot_ratio desc nulls last, county
)

select
    zip,
    post_office_name,
    state_code,
    {{ place_name_key('post_office_name') }}::text as name_key
from named
