{{ config(materialized='table', tags=['marts', 'jobs', 'serving']) }}

/*
    Government programs that help people start or grow a business (#2836). Grain: one row per program_id.
    Source: bronze.bronze_business_program (python -m ingestion.business_programs.load), read from each agency's own page.

    A program is kept while its page was confirmed within 180 days of the newest load, so one that an agency has taken
    down leaves the list, and one bad day at a website does not.
*/

select
    program_id::text                                    as program_id,
    name::text                                          as name,
    agency::text                                        as agency,
    level::text                                         as level,
    state_code::varchar(2)                              as state_code,
    description::text                                   as description,
    website_url::text                                   as website_url,
    source_url::text                                    as source_url,
    fetched_at::timestamptz                             as fetched_at
from {{ source('bronze', 'bronze_business_program') }}
where fetched_at >= (select max(fetched_at) from {{ source('bronze', 'bronze_business_program') }}) - interval '180 days'
