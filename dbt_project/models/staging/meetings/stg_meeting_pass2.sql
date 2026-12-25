{{ config(materialized='view') }}

/*
    Staging (#3076): one Claude Pass 2 read of a meeting (#3042), typed. One row per (video_id, prompt_version, run_at),
    every report loaded, passed or not. is_latest_passed marks the one row per video_id the marts read: the newest
    report whose code checks passed, across prompt versions (#3260), so a pass2-v2 sides re-read replaces the v1 read
    of the same meeting instead of sitting beside it. All JSON extraction is here; the arrays stay jsonb for the marts.
    Names are whole here (bronze keeps the source whole); the marts apply the privacy rules.
*/

select
    p.video_id::text                                                  as video_id,
    p.prompt_version::text                                            as prompt_version,
    p.run_at                                                          as run_at,
    p.passed                                                          as passed,
    {{ pass2_is_latest_passed('p') }}                      as is_latest_passed,
    p.model::text                                                     as model,
    p.cost_usd::numeric(10, 5)                                        as cost_usd,
    p.transcript_id::text                                             as transcript_id,
    p.source_file::text                                               as source_file,
    nullif(trim(p.report #>> '{summary,title}'), '')::text            as summary_title,
    nullif(trim(p.report #>> '{summary,text}'), '')::text             as summary_text,
    nullif(trim(p.report #>> '{meeting,body_heard}'), '')::text       as body_heard,
    nullif(trim(p.report #>> '{meeting,place_heard}'), '')::text      as place_heard,
    -- #3345: asked from pass2-v5 on; null in an earlier read, and for a reply that isn't a real calendar date.
    case when p.report #>> '{meeting,date_heard}' ~ '^(19|20)\d\d-\d\d-\d\d$'
          and pg_input_is_valid(p.report #>> '{meeting,date_heard}', 'date')
         then (p.report #>> '{meeting,date_heard}')::date end         as date_heard,
    (p.report #>> '{meeting,is_public_meeting}')::boolean             as is_public_meeting,
    nullif(p.report ->> 'turns', '')::integer                         as turn_count,
    coalesce(p.report -> 'items', '[]'::jsonb)                        as items,
    coalesce(p.report -> 'votes', '[]'::jsonb)                        as votes,
    coalesce(p.report -> 'outcomes', '{}'::jsonb)                     as outcomes,
    coalesce(p.report -> 'sides_kept', '[]'::jsonb)                   as sides_kept,
    coalesce(p.report -> 'flags', '[]'::jsonb)                        as flags,
    p.loaded_at                                                       as loaded_at
from {{ source('bronze', 'bronze_meeting_pass2') }} as p
