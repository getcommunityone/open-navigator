{{ config(severity='error') }}

/*
#4660: Boston, Columbus, New Brunswick and Indianapolis 2025-on meetings get a jurisdiction_id.
A New Brunswick school-district meeting is not placed on the city. Deerfield, MA takes the town,
which is the government there.

Output: one row per failed check.
*/

with checks as (
    select 'boston' as check_name
    where not exists (
        select 1 from {{ ref('int_recorded_meeting') }}
        where meeting_date >= date '2025-01-01'
          and state_code = 'MA' and jurisdiction_name = 'Boston'
          and coalesce(jurisdiction_type, '') in ('', 'municipality', 'city', 'town')
          and jurisdiction_id = 'boston_2507000'
    )
    union all
    select 'columbus'
    where not exists (
        select 1 from {{ ref('int_recorded_meeting') }}
        where meeting_date >= date '2025-01-01'
          and state_code = 'OH' and jurisdiction_name = 'Columbus'
          and coalesce(jurisdiction_type, '') in ('', 'municipality', 'city', 'town')
          and jurisdiction_id = 'columbus_3918000'
    )
    union all
    select 'new_brunswick_city'
    where not exists (
        select 1 from {{ ref('int_recorded_meeting') }}
        where meeting_date >= date '2025-01-01'
          and state_code = 'NJ' and jurisdiction_name = 'New Brunswick'
          and coalesce(jurisdiction_type, '') in ('', 'municipality', 'city', 'town')
          and jurisdiction_id = 'new_brunswick_3451210'
    )
    union all
    select 'indianapolis'
    where not exists (
        select 1 from {{ ref('int_recorded_meeting') }}
        where meeting_date >= date '2025-01-01'
          and state_code = 'IN'
          and jurisdiction_name in ('Indianapolis', 'Indianapolis city (balance)')
          and jurisdiction_id = 'indianapolis_city_balance__1836003'
    )
    union all
    select 'new_brunswick_school_not_city'
    where exists (
        select 1 from {{ ref('int_recorded_meeting') }}
        where meeting_date >= date '2025-01-01'
          and state_code = 'NJ' and jurisdiction_name = 'New Brunswick'
          and jurisdiction_type = 'school_district'
          and jurisdiction_id = 'new_brunswick_3451210'
    )
    union all
    select 'deerfield_town'
    where not exists (
        select 1 from {{ ref('int_recorded_meeting') }}
        where meeting_date >= date '2025-01-01'
          and state_code = 'MA' and jurisdiction_name = 'Deerfield'
          and coalesce(jurisdiction_type, '') in ('', 'municipality', 'city', 'town')
          and jurisdiction_id = 'deerfield_2501116670'
    )
)
select * from checks
