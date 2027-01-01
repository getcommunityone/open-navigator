{{ config(materialized='view') }}

/*
    Staging (#5940): zero-cost local-embedding matches of sitting official turns onto topic_question_reason
    definitions (python -m llm.policy_questions.match_official_frames).
    Grain: one row per (video_id, transcript_id, turn_id, reason_id).
*/

select
    m.video_id::text                  as video_id,
    m.transcript_id::text             as transcript_id,
    m.turn_id::text                   as turn_id,
    nullif(btrim(m.speaker_label), '')::text as speaker_label,
    nullif(btrim(m.speaker_name), '')::text  as speaker_name,
    m.start_seconds::integer          as start_seconds,
    m.proposition_slug::text          as proposition_slug,
    m.side::text                      as side,
    m.reason_id::text                 as reason_id,
    m.policy_frame_id::text           as policy_frame_id,
    m.everyday_frame::text            as everyday_frame,
    m.match_score::double precision   as match_score,
    m.margin_score::double precision  as margin_score,
    m.excerpt::text                   as excerpt,
    m.model_name::text                as model_name,
    m.matcher_version::text           as matcher_version,
    m.matched_at::timestamptz         as matched_at,
    m.loaded_at::timestamptz          as loaded_at
from {{ source('bronze', 'bronze_official_turn_reason_match') }} as m
