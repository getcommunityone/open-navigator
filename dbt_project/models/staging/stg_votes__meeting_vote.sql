{{ config(materialized='view') }}

/*
    Staging (#1999): one vote spoken in a meeting transcript, typed. One row per (video_id, vote_no). Found without AI
    by llm.votes.extract_votes; the bronze columns are the ones its CREATE_SQL creates.

    Only each video's latest run is kept (rows whose extracted_at is the video's maximum). A re-run upserts in place,
    so a run that finds fewer votes leaves older, higher-numbered rows behind: this drops them.

    Builds as an empty, typed relation until the extractor creates the bronze table, so dbt runs keep passing: an
    honest "not read yet".
*/

{%- set bronze = source('bronze', 'bronze_meeting_vote') -%}
{%- set bronze_exists = execute and adapter.get_relation(
        database=bronze.database, schema=bronze.schema, identifier=bronze.identifier) is not none -%}

{% if bronze_exists %}

with src as (
    select *, max(extracted_at) over (partition by video_id) as latest_extracted_at
    from {{ bronze }}
)

select
    video_id::text                  as video_id,
    vote_no::integer                as vote_no,
    start_seconds::numeric          as start_seconds,
    nullif(motion_text, '')::text   as motion_text,
    result::text                    as result,
    ayes::integer                   as ayes,
    nays::integer                   as nays,
    abstentions::integer            as abstentions,
    unanimous::boolean              as unanimous,
    no_opposition::boolean          as no_opposition,
    call_text::text                 as call_text,
    passage::text                   as passage,
    extractor_version::text         as extractor_version,
    extracted_at::timestamptz       as extracted_at
from src
where extracted_at = latest_extracted_at

{% else %}

select
    cast(null as text)        as video_id,
    cast(null as integer)     as vote_no,
    cast(null as numeric)     as start_seconds,
    cast(null as text)        as motion_text,
    cast(null as text)        as result,
    cast(null as integer)     as ayes,
    cast(null as integer)     as nays,
    cast(null as integer)     as abstentions,
    cast(null as boolean)     as unanimous,
    cast(null as boolean)     as no_opposition,
    cast(null as text)        as call_text,
    cast(null as text)        as passage,
    cast(null as text)        as extractor_version,
    cast(null as timestamptz) as extracted_at
where false

{% endif %}
