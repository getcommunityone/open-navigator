{{
  config(
    materialized='incremental',
    incremental_strategy='append',
    full_refresh=false,
    on_schema_change='ignore',
    tags=['marts', 'event-extraction', 'ai'],
    post_hook=["{{ fill_blank_event_places() }}", "{{ trim_to_best_model() }}"]
  )
}}
-- depends_on: {{ ref('analysis_model_rank') }}
-- #5675: the first post_hook fills the places stored blank, from their own reading.
-- #2699: the second post_hook keeps one model per meeting, the best-ranked (seed analysis_model_rank).

/*
public.event_place — places the AI extracted/geocoded from analyzed events.

GRAIN: one row per (analysis, place). The event's jurisdiction lives in the
standard state_code/state/jurisdiction_* block (from civic_event); the place's OWN
resolved location is place_city / place_state_code / lat-long.

SOURCE : intermediate.int_event_place__reading (bronze.bronze_places_from_ai with its meeting)
TARGET : public.event_place (range-partitioned by extracted_at; bootstrap_event_place; APPEND only).
*/

select
    event_place_id, extraction_key, analysis_id, legacy_event_id, c1_event_id,
    state_code, state, jurisdiction_name, jurisdiction_type, city,
    place_id, raw_text, normalized_address, place_type, street_address, place_city, place_state_code, geocode_query,
    latitude, longitude, geocode_status, linked_decision_ids, linked_item_ids, mention_count,
    source_ai_model, extracted_at
from {{ ref('int_event_place__reading') }}
{% if is_incremental() %}
where extracted_at > (select coalesce(max(extracted_at), '1900-01-01'::timestamp) from {{ this }})
{% endif %}
