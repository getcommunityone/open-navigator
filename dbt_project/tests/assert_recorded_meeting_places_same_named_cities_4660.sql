{{ config(severity='error') }}

/*
#4660: Boston, Columbus, New Brunswick and Indianapolis 2025-on meetings get a jurisdiction_id.
A New Brunswick school-district meeting is not placed on the city. Deerfield, MA takes the town,
which is the government there. Norwalk, CT takes the city, because the city and the town are both
governments.

Output: one row per failed check.
*/

with transcript_place as (
    select distinct on (d.video_id)
        d.video_id,
        nullif(trim(d.state_code), '') as state_code,
        nullif(trim(d.jurisdiction_name), '') as jurisdiction_name,
        nullif(trim(d.jurisdiction_type), '') as jurisdiction_type
    from {{ ref('event_documents') }} as d
    where d.document_type = 'transcript'
      and nullif(trim(d.video_id), '') is not null
      and d.content_tsv is not null
      and d.event_date is not null
      and d.event_date <= current_date
    order by d.video_id, d.content_length desc nulls last
),

checks as (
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
    -- Served jurisdiction_type becomes the city's type once a meeting is placed, so
    -- this check reads the transcript's own type. It also fails when no such
    -- school-district meeting is in the catalog, so the check cannot pass vacuously.
    select 'new_brunswick_school_not_city'
    where not exists (
        select 1
        from {{ ref('int_recorded_meeting') }} as r
        inner join transcript_place as d on d.video_id = r.video_id
        where r.meeting_date >= date '2025-01-01'
          and d.state_code = 'NJ'
          and d.jurisdiction_name = 'New Brunswick'
          and d.jurisdiction_type = 'school_district'
    )
    or exists (
        select 1
        from {{ ref('int_recorded_meeting') }} as r
        inner join transcript_place as d on d.video_id = r.video_id
        where r.meeting_date >= date '2025-01-01'
          and d.state_code = 'NJ'
          and d.jurisdiction_name = 'New Brunswick'
          and d.jurisdiction_type = 'school_district'
          and r.jurisdiction_id = 'new_brunswick_3451210'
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
    union all
    select 'norwalk_city'
    where not exists (
        select 1 from {{ ref('int_recorded_meeting') }}
        where meeting_date >= date '2025-01-01'
          and state_code = 'CT' and jurisdiction_name = 'Norwalk'
          and coalesce(jurisdiction_type, '') in ('', 'municipality', 'city', 'town')
          and jurisdiction_id = 'norwalk_0955990'
    )
)
select * from checks
