{{
    config(
        materialized='view',
        tags=['staging', 'ai-extraction']
    )
}}

/*
stg_decision_media_anchor: the discussion window the analysis gave each decision (#559).

GRAIN : one row per (analysis_id, decision_id). PK: decision_media_anchor_id = md5(analysis_id || '|' || decision_id).
        analysis_id is event_meeting.event_meeting_id, the stable meeting id (#2691), the same id as
        event_decision.analysis_id.
SOURCE: bronze.bronze_events_analysis_ai.structured_analysis -> decisions[] -> media_anchor, only the analysis
        int_preferred_event_analysis picks for the meeting (the one event_decision serves).

A window is set only when both bounds are clean, non-negative numbers, end >= start and end is at most 172,800 seconds (48 hours; a larger number is a
mis-read value, not a time in a recording); otherwise both are null, so
the two columns are either both null or both set. A decision with no usable window keeps its row (both null): the
reader can count decisions with and without a window. A decision_id that repeats inside one analysis takes the
earliest start and the latest end across its entries, so no entry loses a passage.
*/

with analysed as (
    select
        k.event_meeting_id                                   as analysis_id,
        x.decision ->> 'decision_id'                         as decision_id,
        {{ safe_nonnegative_double("x.decision -> 'media_anchor' ->> 'timestamp_start_seconds'") }} as raw_start,
        {{ safe_nonnegative_double("x.decision -> 'media_anchor' ->> 'timestamp_end_seconds'") }}   as raw_end
    from {{ source('bronze', 'bronze_events_analysis_ai') }} as a
    inner join {{ ref('int_preferred_event_analysis') }} as p on p.analysis_id = a.id
    inner join {{ ref('int_event_meeting_key') }} as k on k.analysis_source_id = a.id
    cross join lateral jsonb_array_elements(
        case when jsonb_typeof(a.structured_analysis -> 'decisions') = 'array'
             then a.structured_analysis -> 'decisions' else '[]'::jsonb end
    ) as x(decision)
    where nullif(btrim(x.decision ->> 'decision_id'), '') is not null
),

clean as (
    select
        analysis_id,
        decision_id,
        case when raw_start is not null and raw_end is not null and raw_end >= raw_start and raw_end <= 172800 then raw_start end as window_start,
        case when raw_start is not null and raw_end is not null and raw_end >= raw_start and raw_end <= 172800 then raw_end end   as window_end
    from analysed
)

select
    md5(analysis_id::text || '|' || decision_id)             as decision_media_anchor_id,
    analysis_id,
    decision_id,
    (min(window_start))::numeric(12, 3)                      as window_start_seconds,
    (max(window_end))::numeric(12, 3)                        as window_end_seconds
from clean
group by analysis_id, decision_id
