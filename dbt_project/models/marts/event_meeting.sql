{{
  config(
    materialized='incremental',
    incremental_strategy='append',
    full_refresh=false,
    on_schema_change='fail',
    tags=['marts', 'event-extraction', 'ai'],
    post_hook=[
      "{{ refresh_meeting_to_best_model() }}",
      "{{ apply_reviewed_meeting_summary() }}",
      "{{ clear_demo_body_name() }}"
    ]
  )
}}
-- depends_on: {{ ref('analysis_model_rank') }}
-- depends_on: {{ ref('reviewed_meeting_summary') }}
-- #2699: the post_hook keeps one model per meeting, the best-ranked (seed analysis_model_rank).
-- #5549: the last post_hook clears a leftover Tuscaloosa demo label from body_name, on stored rows too.

/*
public.event_meeting — the meeting-level parent for the AI-extraction family.

GRAIN: one row per analysis (= one analyzed meeting). This is the PARENT that
the child extraction marts (event_person/event_decision/event_bill/event_place/
event_financial_item/event_topic) reference via their analysis_id -> event_meeting_id.

SOURCE : bronze.bronze_meetings_from_ai   BRIDGE : source_event_id == analysis.id;
         analysis.event_id -> civic_event.legacy_id (enforced FK)
TARGET : public.event_meeting — NON-partitioned (single-column PK so children can
         FK into it). Created by `bootstrap_event_meeting`; APPEND only.

Unlike the partitioned children, event_meeting is a plain table keyed on
event_meeting_id. Keep the parent DDL in bootstrap_event_meeting in sync with this SELECT.

event_meeting_id is NOT the bronze analysis id (#2691). Rows before 2026-12-08 carry the
analysis id of an earlier bronze load; newer rows get max(id)+n. One row per video from then
on. To go from a bronze analysis id to a meeting, use int_event_meeting_key.
*/

with src_raw as (
    select *
    from {{ ref('bronze_meetings_from_ai') }}
    {% if is_incremental() %}
    where extracted_at > (select coalesce(max(extracted_at), '1900-01-01'::timestamp) from {{ this }})
    {% endif %}
),

src as (
    select * from (
        select *, row_number() over (
            partition by source_event_id order by extracted_at desc
        ) as _rn
        from src_raw
    ) d where _rn = 1
),

-- One analysis per video (#519): Gemini preferred over Gemma (see
-- int_preferred_event_analysis / analysis-model-preference.md).
analysis as (
    select analysis_id, legacy_event_id
    from {{ ref('int_preferred_event_analysis') }}
),

events as (
    select legacy_id, id as c1_event_id, state as state_code,
           jurisdiction_name, jurisdiction_type, city
    from {{ source('civic_core', 'civic_event') }}
)

, candidates as (
select
    s.source_event_id,
    a.legacy_event_id,
    e.c1_event_id,

    e.state_code,
    {{ state_code_to_name('e.state_code') }}    as state,
    e.jurisdiction_name,
    e.jurisdiction_type,
    e.city,

    s.meeting_id,
    s.body_name,
    {{ coerce_plausible_meeting_date('s.meeting_date', 's.meeting_id') }} as meeting_date,
    s.event_date,
    -- Drop Tuscaloosa demo labels when the warehouse place is not Tuscaloosa (#593).
    case
      when s.jurisdiction ~* 'tuscaloosa'
       and coalesce(e.jurisdiction_name, '') !~* 'tuscaloosa'
       and coalesce(e.city, '') !~* 'tuscaloosa'
      then null
      when s.jurisdiction ~* '^[[:space:]]*tuscaloosa(_|[[:space:]])?0*[0-9]+[[:space:]]*$'
        or s.jurisdiction ~* '^[[:space:]]*city_of_tuscaloosa'
      then null
      else s.jurisdiction
    end as jurisdiction,
    s.meeting_summary,
    s.agenda_summary,
    s.session_info,

    s.video_id,
    s.source_ai_model,
    s.extracted_at

from src s
inner join analysis a on a.analysis_id = s.source_event_id
left join events   e on e.legacy_id   = a.legacy_event_id
-- Junk-channel gate (#1771): a video of a channel the classifier positively flags
-- (junk / non-government) is never a served meeting. Every child mart reaches the
-- AI-read path through this table, so gating here gates them. APPEND-only: this
-- stops new rows only; rows already present are removed by
-- `python -m ingestion.youtube.purge_gated_meetings --apply`.
left join {{ ref('int_youtube_gated_video') }} gv on gv.video_id = s.video_id
where gv.video_id is null
),

-- Stable meeting ids (#2691). Bronze analysis ids get renumbered when the analysis table
-- is reloaded, and an old id can come back on another video, so the bronze id is not a
-- safe key for an append-only table that ~30 tables reference. A video keeps the id it
-- was first given; a video new to this table gets the next id after the current maximum.
-- Children find their meeting through int_event_meeting_key (bronze id -> video -> id).
-- A re-analysis of a video already here adds no second row (its children attach to the
-- existing one).
fresh as (
    select
        c.*,
        row_number() over (
            partition by c.video_id order by c.extracted_at desc, c.source_event_id desc
        ) as _vrn
    from candidates c
    {% if is_incremental() %}
    where c.video_id is null
       or not exists (select 1 from {{ this }} t where t.video_id = c.video_id)
    {% endif %}
)

select
    {% if is_incremental() %}
    (
        (select coalesce(max(t.event_meeting_id), 0) from {{ this }} t)
        + row_number() over (order by f.extracted_at, f.source_event_id)
    )::integer                                  as event_meeting_id,
    {% else %}
    f.source_event_id                           as event_meeting_id,
    {% endif %}
    f.legacy_event_id,
    f.c1_event_id,
    f.state_code,
    f.state,
    f.jurisdiction_name,
    f.jurisdiction_type,
    f.city,
    f.meeting_id,
    f.body_name,
    f.meeting_date,
    f.event_date,
    f.jurisdiction,
    f.meeting_summary,
    f.agenda_summary,
    f.session_info,
    f.video_id,
    f.source_ai_model,
    f.extracted_at
from fresh f
where f.video_id is null or f._vrn = 1

