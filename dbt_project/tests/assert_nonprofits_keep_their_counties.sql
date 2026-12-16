{{ config(severity='error', tags=['nonprofits']) }}

/*
#3827: every county row of jurisdiction_state_aggregate comes from int_nonprofits_unified.census_county_name. When the NCCS
table lost its counties, the build still passed and the county pages lost their counts. About 84% of nonprofits have a
county (December 2026), so fewer than 70% means the source or the EIN join broke.

Output: one row when the share is too low.
*/

select count(*) as nonprofits, count(census_county_name) as with_county
from {{ ref('int_nonprofits_unified') }}
having count(census_county_name) < 0.70 * count(*)
