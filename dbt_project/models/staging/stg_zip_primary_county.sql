/*
    Staging: the one county each ZIP is assigned to (#2549).
    Grain: one row per 5-digit ZIP. Source: HUD USPS ZIP-county crosswalk (bronze_jurisdictions_zip_county).
    A ZIP can span counties; it goes to the county with the largest share of its addresses
    (tot_ratio), ties to the lower county FIPS. Used to place providers that carry a ZIP but no county.
*/
select distinct on (zip)
    zip::text                    as zip,
    county::text                 as county_fips,
    usps_zip_pref_state::text    as state_code
from {{ source('bronze', 'bronze_jurisdictions_zip_county') }}
order by zip, tot_ratio desc nulls last, county
