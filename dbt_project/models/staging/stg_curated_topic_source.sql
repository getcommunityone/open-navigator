{{ config(materialized='view', tags=['staging', 'curated']) }}

/*
    Staging (#2205): hand-verified news stories and official pages per topic and place, from the
    curated_topic_source seed. Grain: one row per url. Trims text and types the dates; no other change.
*/

select
    btrim(url)::text              as url,
    btrim(title)::text            as title,
    btrim(outlet)::text           as outlet,
    published_date::date          as published_date,
    btrim(kind)::text             as kind,
    btrim(topic_slug)::text       as topic_slug,
    topic_id::integer             as topic_id,
    btrim(jurisdiction_id)::text  as jurisdiction_id,
    added_on::date                as added_on,
    nullif(btrim(note), '')::text as note
from {{ ref('curated_topic_source') }}
