{{
  config(
    materialized='incremental',
    incremental_strategy='append',
    full_refresh=false,
    on_schema_change='fail',
    tags=['marts', 'event-extraction', 'ai'],
    post_hook=["{{ trim_to_best_model() }}"]
  )
}}
-- depends_on: {{ ref('analysis_model_rank') }}
-- #2699: the post_hook keeps one model per meeting, the best-ranked (seed analysis_model_rank).

/*
public.event_bill — legislation/bills the AI referenced in analyzed events.

GRAIN: one row per (analysis, legislation reference). `year` is a calendar-year
string per repo convention.

SOURCE : bronze.bronze_bills_from_ai   BRIDGE : source_event_id -> analysis.id -> civic_event.legacy_id
TARGET : public.event_bill (range-partitioned by extracted_at; bootstrap_event_bill; APPEND only).
*/

with src_raw as (
    select *
    from {{ ref('bronze_bills_from_ai') }}
    {% if is_incremental() %}
    where extracted_at > (select coalesce(max(extracted_at), '1900-01-01'::timestamp) from {{ this }})
    {% endif %}
),

src as (
    select * from (
        select *, row_number() over (
            partition by source_event_id_leg_id order by extracted_at desc, title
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
    md5(s.source_event_id_leg_id)               as event_bill_id,
    s.source_event_id_leg_id                    as extraction_key,
    mk.event_meeting_id                           as analysis_id,
    a.legacy_event_id,
    e.c1_event_id,

    e.state_code,
    {{ state_code_to_name('e.state_code') }}    as state,
    e.jurisdiction_name,
    e.jurisdiction_type,
    e.city,

    s.leg_id,
    s.leg_type,
    s.official_number,
    s.title,
    s.status,
    s.relevance,

    s.source_ai_model,
    s.extracted_at

from src s
join meeting_keys mk on mk.analysis_source_id = s.source_event_id
left join analysis a on a.analysis_id = s.source_event_id
left join events   e on e.legacy_id   = a.legacy_event_id
