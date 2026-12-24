{{
    config(
        materialized='table',
        unique_key='event_policy_decision_id',
        tags=['marts', 'policy-analysis', 'text', 'ai'],
        post_hook=["{{ gold_pk_post_hook('event_policy_decision_id') }}"]
    )
}}

/*
public.event_policy_decision — policy decisions extracted by the TEXT/policy
transcript-analysis pipeline (Pipeline A), surfaced with resolved geography.

GRAIN: one row per (source_event_id, decision_id, source_ai_model).

SOURCE : stg_policy_decisions (bronze.bronze_policy_decisions)
BRIDGE : video_id -> public.event_youtube_with_jurisdiction (resolved jurisdiction
         + event_date). No clean public event PK exists for these videos
         (civic_event 'youtube|<id>' bridge has zero coverage), so we carry
         video_id + jurisdiction_id and FK the resolved jurisdiction instead.
DATE   : the video catalog's date, else the date on the video's own transcript
         (event_documents, one row per video_id) when it is plausible (#2049).
         The catalog has no date for about three in ten of these videos.
PLACE  : the video catalog's place, else the place the meetings list gives the
         recording (int_recorded_meeting), so both name the same government
         (#2049). A video reviewed as naming no government is blank in both.
TARGET : public.event_policy_decision (table).
*/

with decisions as (
    select * from {{ ref('stg_policy_decisions') }}
),

-- Only these videos are looked up, so neither lookup reads the whole catalog.
decided_video as materialized (
    select distinct video_id from decisions where video_id is not null
),

geo as materialized (
    select
        video_id,
        jurisdiction_id,
        jurisdiction_name,
        jurisdiction_type,
        state_code,
        state,
        event_date
    from {{ ref('event_youtube_with_jurisdiction') }}
    where video_id in (select video_id from decided_video)
),

transcript_date as materialized (
    select
        video_id,
        min(event_date) as event_date
    from {{ ref('event_documents') }}
    where video_id in (select video_id from decided_video)
      and event_date between date '1990-01-01' and current_date + 1
    group by video_id
)

select
    -- primary key
    md5(d.source_event_id || '|' || d.decision_id || '|' || d.source_ai_model)
                                            as event_policy_decision_id,
    d.extraction_key,

    -- source / bridge keys
    d.source_event_id,
    d.video_id,
    d.decision_id,
    d.subject_id,

    -- resolved geography (jurisdiction_id is the FK)
    coalesce(g.jurisdiction_id, m.jurisdiction_id)      as jurisdiction_id,
    case when g.jurisdiction_id is null and m.jurisdiction_id is not null
         then m.jurisdiction_name else g.jurisdiction_name end as jurisdiction_name,
    case when g.jurisdiction_id is null and m.jurisdiction_id is not null
         then m.jurisdiction_type else g.jurisdiction_type end as jurisdiction_type,
    case when g.jurisdiction_id is null and m.jurisdiction_id is not null
         then m.state_code else g.state_code end        as state_code,
    case when g.jurisdiction_id is null and m.jurisdiction_id is not null
         then m.state else g.state end                  as state,
    coalesce(g.event_date, t.event_date)    as event_date,

    -- decision content
    d.headline,
    d.outcome,
    d.primary_theme,
    d.legislation_refs,
    d.vote_tally,

    -- provenance
    d.source_ai_model,
    d.extracted_at

from decisions d
left join geo g on g.video_id = d.video_id
left join {{ ref('int_recorded_meeting') }} m on m.video_id = d.video_id
left join transcript_date t on t.video_id = d.video_id
