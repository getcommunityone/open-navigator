{{ config(materialized='view') }}

/*
    Staging (#3390): the capacity a speaker states in a meeting transcript, typed. One row per (video_id, transcript_id,
    speaker_label, speaker_capacity, org_key). Found by code (llm.mentions.capacity); there is no transcript text here.
    The meeting_speaker_capacity mart picks the latest transcript, applies the privacy gate and matches the org name.
*/

select
    c.video_id::text                    as video_id,
    c.transcript_id::text               as transcript_id,
    c.speaker_label::text               as speaker_label,
    c.speaker_capacity::text            as speaker_capacity,
    c.org_key::text                     as org_key,
    nullif(btrim(c.speaker_org_name), '')::text as speaker_org_name,
    c.evidence_turn_id::text            as evidence_turn_id,
    c.start_seconds::integer            as start_seconds,
    c.rule::text                        as rule,
    c.version::text                     as version,
    c.extracted_at                      as extracted_at,
    c.loaded_at                         as loaded_at
from {{ source('bronze', 'bronze_meeting_speaker_capacity') }} as c
