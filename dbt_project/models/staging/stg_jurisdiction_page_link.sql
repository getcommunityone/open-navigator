{{ config(materialized='view', tags=['staging', 'help']) }}

/*
staging.stg_jurisdiction_page_link (#5588): the links our survey of government websites saved, typed, with the host of
the link and of the page it was on. Grain: one row per (jurisdiction_id, kind, url), the bronze primary key.

SOURCE: bronze.bronze_jurisdiction_page_link (scrapers.discovery.survey_meeting_sources writes it).
*/

select
    jurisdiction_id::text                       as jurisdiction_id,
    kind::text                                  as kind,
    url::text                                   as url,
    nullif(btrim(link_text), '')::text          as link_text,
    found_on::text                              as found_on,
    surveyed_at::date                           as read_date,
    {{ web_host('url') }}::text                 as url_host,
    {{ web_host('found_on') }}::text            as found_on_host
from {{ source('bronze', 'bronze_jurisdiction_page_link') }}
where found_on is not null
