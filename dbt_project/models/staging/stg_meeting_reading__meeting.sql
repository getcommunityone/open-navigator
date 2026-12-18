{{ config(materialized='view') }}

/*
    Staging (#3006, #3323): one row per meeting considered for unit readings on one topic, typed, with why it is read
    or held back (status). The builder that lands the bronze table is not on main, so this builds as an empty, typed
    relation when the table is missing.
*/

{%- set bronze = source('bronze', 'bronze_meeting_reading_meeting') -%}
{%- set bronze_exists = execute and adapter.get_relation(
        database=bronze.database, schema=bronze.schema, identifier=bronze.identifier) is not none -%}

{% if bronze_exists %}

select
    s.video_id::text                             as video_id,
    s.topic_slug::text                           as topic_slug,
    s.source::text                               as source,
    s.meeting_id::text                           as meeting_id,
    upper(s.state_code)::text                    as state_code,
    nullif(s.jurisdiction_id, '')::text          as jurisdiction_id,
    nullif(btrim(s.jurisdiction_name), '')::text as jurisdiction_name,
    s.meeting_date::date                         as meeting_date,
    nullif(btrim(s.meeting_title), '')::text     as meeting_title,
    s.status::text                               as status,
    s.same_meeting_as::text                      as same_meeting_as,
    s.has_timing::boolean                        as has_timing,
    s.status_note::text                          as status_note,
    s.builder_version::text                      as builder_version,
    s.built_at                                   as built_at
from {{ bronze }} as s

{% else %}

select
    cast(null as text)        as video_id,
    cast(null as text)        as topic_slug,
    cast(null as text)        as source,
    cast(null as text)        as meeting_id,
    cast(null as text)        as state_code,
    cast(null as text)        as jurisdiction_id,
    cast(null as text)        as jurisdiction_name,
    cast(null as date)        as meeting_date,
    cast(null as text)        as meeting_title,
    cast(null as text)        as status,
    cast(null as text)        as same_meeting_as,
    cast(null as boolean)     as has_timing,
    cast(null as text)        as status_note,
    cast(null as text)        as builder_version,
    cast(null as timestamptz) as built_at
where false

{% endif %}
