{{ config(materialized='view') }}

/*
    Staging (#3006): the CURRENT units of each meeting, typed. One row per reading_unit_id. No words and no name here:
    the unit's text and the name a speaker gave stay in bronze (#2313); a count needs neither. A unit whose speaker may
    be a minor is carried with possible_minor = true so every reader can leave it out.
    Builds as an empty, typed relation until `python -m ingestion.meetings.reading_units` first creates the table.
*/

{%- set bronze = source('bronze', 'bronze_meeting_reading_unit') -%}
{%- set bronze_exists = execute and adapter.get_relation(
        database=bronze.database, schema=bronze.schema, identifier=bronze.identifier) is not none -%}

{% if bronze_exists %}

select
    s.reading_unit_id::text          as reading_unit_id,
    s.video_id::text                 as video_id,
    s.topic_slug::text               as topic_slug,
    s.source::text                   as source,
    upper(s.state_code)::text        as state_code,
    s.unit_kind::text                as unit_kind,
    s.unit_index::integer            as unit_index,
    s.start_seconds::numeric(10, 3)  as start_seconds,
    s.end_seconds::numeric(10, 3)    as end_seconds,
    s.start_key::text                as start_key,
    s.sent_text_sha256::text         as sent_text_sha256,
    s.match_basis::text              as match_basis,
    s.public_evidence::text          as public_evidence,
    s.possible_minor::boolean        as possible_minor,
    s.is_readable::boolean           as is_readable,
    s.builder_version::text          as builder_version
from {{ bronze }} as s
where s.is_current

{% else %}

select
    cast(null as text)            as reading_unit_id,
    cast(null as text)            as video_id,
    cast(null as text)            as topic_slug,
    cast(null as text)            as source,
    cast(null as text)            as state_code,
    cast(null as text)            as unit_kind,
    cast(null as integer)         as unit_index,
    cast(null as numeric(10, 3))  as start_seconds,
    cast(null as numeric(10, 3))  as end_seconds,
    cast(null as text)            as start_key,
    cast(null as text)            as sent_text_sha256,
    cast(null as text)            as match_basis,
    cast(null as text)            as public_evidence,
    cast(null as boolean)         as possible_minor,
    cast(null as boolean)         as is_readable,
    cast(null as text)            as builder_version
where false

{% endif %}
