{{
  config(
    materialized='incremental',
    incremental_strategy='append',
    full_refresh=false,
    on_schema_change='ignore',
    tags=['marts', 'event-extraction', 'ai'],
    post_hook=["{{ trim_to_best_model() }}", "{{ mask_home_places() }}", "{{ mask_home_decision_refs() }}"]
  )
}}
-- depends_on: {{ ref('analysis_model_rank') }}
-- depends_on: {{ ref('stg_places__home_address') }}
-- #5560: the post-hooks copy private home addresses to bronze.place_home_address and blank them, old rows and new. A row
-- with no copy is never blanked: the build fails and rolls back instead.
-- #2699: the post_hook keeps one model per meeting, the best-ranked (seed analysis_model_rank).

/*
public.event_place — places the AI extracted/geocoded from analyzed events.

GRAIN: one row per (analysis, place). The event's jurisdiction lives in the
standard state_code/state/jurisdiction_* block (from civic_event); the place's OWN
resolved location is place_city / place_state_code / lat-long.

SOURCE : bronze.bronze_places_from_ai      BRIDGE : source_event_id -> analysis.id -> civic_event.legacy_id
TARGET : public.event_place (range-partitioned by extracted_at; bootstrap_event_place; APPEND only).
*/

with src_raw as (
    select *
    from {{ ref('bronze_places_from_ai') }}
    {% if is_incremental() %}
    where extracted_at > (select coalesce(max(extracted_at), '1900-01-01'::timestamp) from {{ this }})
    {% endif %}
),

src as (
    select * from (
        select *, row_number() over (
            partition by source_event_id_place_id order by extracted_at desc, mention_count desc nulls last
        ) as _rn
        from src_raw
    ) d where _rn = 1
),

analysis as (
    select id as analysis_id, event_id as legacy_event_id
    from {{ source('bronze', 'bronze_events_analysis_ai') }}
),

events as (
    select legacy_id, id as c1_event_id, state as state_code,
           jurisdiction_name, jurisdiction_type, city
    from {{ source('civic_core', 'civic_event') }}
),

-- Parent guard: only emit child rows whose analysis_id has a matching
-- event_meeting parent (satisfies the enforced FK; analysis-cache -> bronze
-- promotion can leave orphan child extractions without a meeting-level row).
meeting_keys as (
    -- Through the video, not the bronze id (#2691): bronze ids get renumbered.
    select analysis_source_id, event_meeting_id from {{ ref('int_event_meeting_key') }}
)

select
    md5(s.source_event_id_place_id)             as event_place_id,
    s.source_event_id_place_id                  as extraction_key,
    mk.event_meeting_id                           as analysis_id,
    a.legacy_event_id,
    e.c1_event_id,

    e.state_code,
    {{ state_code_to_name('e.state_code') }}    as state,
    e.jurisdiction_name,
    e.jurisdiction_type,
    e.city,

    s.place_id,
    s.raw_text,
    s.normalized_address,
    s.place_type,
    s.street_address,
    s.city                                      as place_city,
    s.state_code                                as place_state_code,
    s.geocode_query,
    s.latitude,
    s.longitude,
    s.geocode_status,
    s.linked_decision_ids,
    s.linked_item_ids,
    s.mention_count,

    s.source_ai_model,
    s.extracted_at

from src s
join meeting_keys mk on mk.analysis_source_id = s.source_event_id
left join analysis a on a.analysis_id = s.source_event_id
left join events   e on e.legacy_id   = a.legacy_event_id
